from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.graph.service import GraphService
from app.models import Document, Entity, Mention, Note, Relationship, User
from app.schemas.graph import (
    EdgeDetail,
    GraphEdge,
    GraphNeighborsResponse,
    GraphNode,
    GraphNodeDetail,
    GraphPath,
    GraphResponse,
    GraphStats,
)
from app.schemas.relationship import RelationshipCreate, RelationshipUpdate
from app.services.audit import audit
from app.services.ingestion import _upsert_relationship
from app.services.serializers import relationship_out
from app.services.timeline import record_event

router = APIRouter(prefix="/graph", tags=["graph"])


def _split(values: list[str] | None) -> list[str]:
    output: list[str] = []
    for value in values or []:
        for part in value.split(","):
            part = part.strip()
            if part and part not in output:
                output.append(part)
    return output


@router.get("", response_model=GraphResponse)
def get_graph(
    q: str | None = Query(default=None, max_length=300),
    types: list[str] | None = Query(default=None),
    rel_types: list[str] | None = Query(default=None),
    limit: int = Query(default=150, ge=1, le=500),
    center: str | None = Query(default=None),
    depth: int = Query(default=1, ge=1, le=3),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GraphResponse:
    try:
        return GraphService(db).get_graph(
            user.id,
            types=_split(types),
            relationship_types=_split(rel_types),
            limit=limit,
            center=center,
            depth=depth,
            search=q,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/stats", response_model=dict)
def graph_stats(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    return {
        **GraphService(db).sql.stats(user.id),
        "store": GraphService(db).store_name(),
    }


@router.get("/node/{entity_id}", response_model=GraphNodeDetail)
def graph_node(
    entity_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GraphNodeDetail:
    entity = db.scalar(select(Entity).where(Entity.id == entity_id, Entity.user_id == user.id))
    if not entity:
        raise HTTPException(status_code=404, detail="Node not found")
    outgoing = db.scalars(
        select(Relationship).where(
            Relationship.source_id == entity.id, Relationship.user_id == user.id
        ).limit(300)
    ).all()
    incoming = db.scalars(
        select(Relationship).where(
            Relationship.target_id == entity.id, Relationship.user_id == user.id
        ).limit(300)
    ).all()
    node_ids = {rel.target_id for rel in outgoing} | {rel.source_id for rel in incoming}
    nodes = {
        node.id: node
        for node in db.scalars(select(Entity).where(Entity.id.in_(node_ids))).all()
    } if node_ids else {}

    mentions = db.scalars(
        select(Mention).where(Mention.entity_id == entity.id).limit(200)
    ).all()
    document_ids = {mention.document_id for mention in mentions if mention.document_id}
    note_ids = {mention.note_id for mention in mentions if mention.note_id}
    documents = [
        {"id": document.id, "title": document.title, "status": document.status}
        for document in db.scalars(
            select(Document).where(Document.id.in_(document_ids), Document.user_id == user.id)
        ).all()
    ] if document_ids else []
    notes = [
        {"id": note.id, "title": note.title}
        for note in db.scalars(
            select(Note).where(Note.id.in_(note_ids), Note.user_id == user.id)
        ).all()
    ] if note_ids else []

    def edge(rel: Relationship, source: Entity | None, target: Entity | None) -> GraphEdge:
        return GraphEdge(
            id=rel.id,
            source=rel.source_id,
            target=rel.target_id,
            type=rel.type,
            confidence=rel.confidence,
            evidence=rel.evidence,
            document_id=rel.document_id,
            note_id=rel.note_id,
            status=rel.status,
            origin=rel.origin,
        )

    return GraphNodeDetail(
        node=GraphNode(
            id=entity.id,
            name=entity.name,
            type=entity.type,
            description=entity.description,
            confidence=entity.confidence,
            mention_count=entity.mention_count,
        ),
        incoming=[edge(rel, nodes.get(rel.source_id), entity) for rel in incoming],
        outgoing=[edge(rel, entity, nodes.get(rel.target_id)) for rel in outgoing],
        documents=documents,
        notes=notes,
        degree=len(outgoing) + len(incoming),
    )


@router.get("/neighbors/{entity_id}", response_model=GraphNeighborsResponse)
def graph_neighbors(
    entity_id: str,
    depth: int = Query(default=1, ge=1, le=3),
    limit: int = Query(default=100, ge=1, le=500),
    types: list[str] | None = Query(default=None),
    rel_types: list[str] | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GraphNeighborsResponse:
    center = db.scalar(
        select(Entity).where(Entity.id == entity_id, Entity.user_id == user.id)
    )
    if not center:
        raise HTTPException(status_code=404, detail="Node not found")
    response = GraphService(db).get_neighbors(
        user.id,
        entity_id,
        depth=depth,
        limit=limit,
        types=_split(types),
        relationship_types=_split(rel_types),
    )
    return GraphNeighborsResponse(
        center=GraphNode(
            id=center.id,
            name=center.name,
            type=center.type,
            description=center.description,
            confidence=center.confidence,
            mention_count=center.mention_count,
        ),
        nodes=response.nodes,
        edges=response.edges,
        stats=response.stats,
    )


@router.get("/path", response_model=GraphPath)
def graph_path(
    source: str,
    target: str,
    max_depth: int = Query(default=6, ge=1, le=10),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GraphPath:
    path = GraphService(db).shortest_path(user.id, source, target, max_depth)
    if not path:
        raise HTTPException(status_code=404, detail="No path found within the requested depth")
    return path


@router.get("/relationships/{relationship_id}", response_model=EdgeDetail)
def relationship_detail(
    relationship_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EdgeDetail:
    rel = db.scalar(
        select(Relationship).where(
            Relationship.id == relationship_id, Relationship.user_id == user.id
        )
    )
    if not rel:
        raise HTTPException(status_code=404, detail="Relationship not found")
    source = db.get(Entity, rel.source_id)
    target = db.get(Entity, rel.target_id)
    if not source or not target:
        raise HTTPException(status_code=404, detail="Relationship endpoints no longer exist")
    document = db.get(Document, rel.document_id) if rel.document_id else None
    note = db.get(Note, rel.note_id) if rel.note_id else None
    return EdgeDetail(
        edge=GraphEdge(
            id=rel.id,
            source=rel.source_id,
            target=rel.target_id,
            type=rel.type,
            confidence=rel.confidence,
            evidence=rel.evidence,
            document_id=rel.document_id,
            note_id=rel.note_id,
            status=rel.status,
            origin=rel.origin,
        ),
        source=GraphNode(
            id=source.id, name=source.name, type=source.type, description=source.description,
            confidence=source.confidence, mention_count=source.mention_count,
        ),
        target=GraphNode(
            id=target.id, name=target.name, type=target.type, description=target.description,
            confidence=target.confidence, mention_count=target.mention_count,
        ),
        document_title=document.title if document else None,
        note_title=note.title if note else None,
    )


@router.post("/relationships", response_model=dict, status_code=201)
def create_relationship(
    payload: RelationshipCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if payload.source_id == payload.target_id:
        raise HTTPException(status_code=422, detail="A relationship needs two different entities")
    source = db.scalar(
        select(Entity).where(Entity.id == payload.source_id, Entity.user_id == user.id)
    )
    target = db.scalar(
        select(Entity).where(Entity.id == payload.target_id, Entity.user_id == user.id)
    )
    if not source or not target:
        raise HTTPException(status_code=404, detail="Source or target entity not found")
    try:
        rel_type = payload.normalized_type()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    relationship = _upsert_relationship(
        db, user.id, source, target, rel_type, payload.confidence, payload.evidence,
        status="accepted", origin="manual",
    )
    db.commit()
    db.refresh(relationship)
    GraphService(db).sync_entities([source, target])
    GraphService(db).sync_relationships([relationship])
    audit(
        db, user.id, "relationship.created", "relationship", relationship.id,
        {"source": source.name, "target": target.name, "type": rel_type},
    )
    record_event(
        db, user.id, "relationship.created",
        f"Linked {source.name} → {target.name}", rel_type,
        "relationship", relationship.id,
    )
    db.commit()
    return {
        "relationship": relationship_out(relationship, source, target).model_dump(),
        "message": "Relationship created with user-provided evidence.",
    }


@router.put("/relationships/{relationship_id}", response_model=dict)
def update_relationship(
    relationship_id: str,
    payload: RelationshipUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    rel = db.scalar(
        select(Relationship).where(
            Relationship.id == relationship_id, Relationship.user_id == user.id
        )
    )
    if not rel:
        raise HTTPException(status_code=404, detail="Relationship not found")
    old_type = rel.type
    if payload.type:
        try:
            rel.type = RelationshipCreate(
                source_id=rel.source_id, target_id=rel.target_id, type=payload.type
            ).normalized_type()
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    if payload.confidence is not None:
        rel.confidence = payload.confidence
    if payload.evidence is not None:
        rel.evidence = payload.evidence
    rel.origin = "manual"
    db.commit()
    db.refresh(rel)
    graph = GraphService(db)
    if old_type != rel.type:
        graph.delete_relationship(rel.id)
    graph.sync_relationships([rel])
    audit(db, user.id, "relationship.updated", "relationship", rel.id)
    source = db.get(Entity, rel.source_id)
    target = db.get(Entity, rel.target_id)
    return {"relationship": relationship_out(rel, source, target).model_dump()}


@router.delete("/relationships/{relationship_id}", status_code=204)
def delete_relationship(
    relationship_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from fastapi import Response

    rel = db.scalar(
        select(Relationship).where(
            Relationship.id == relationship_id, Relationship.user_id == user.id
        )
    )
    if not rel:
        raise HTTPException(status_code=404, detail="Relationship not found")
    rel_id = rel.id
    db.delete(rel)
    db.commit()
    GraphService(db).delete_relationship(rel_id)
    audit(db, user.id, "relationship.deleted", "relationship", rel_id)
    record_event(db, user.id, "relationship.deleted", "Removed relationship", "", "relationship", rel_id)
    db.commit()
    return Response(status_code=204)


@router.post("/rebuild", response_model=dict)
def rebuild_graph(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    try:
        count = GraphService(db).rebuild(user.id)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"message": "Neo4j projection rebuilt", "synced": count}
