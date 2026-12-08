from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.graph.service import GraphService
from app.models import Document, Entity, Mention, Note, Relationship, User
from app.nlp.normalize import normalize_name
from app.schemas.common import Page
from app.schemas.entity import (
    ENTITY_TYPES,
    DuplicateSuggestion,
    EntityCreate,
    EntityDetail,
    EntityOut,
    EntityUpdate,
    MergeRequest,
)
from app.services.audit import audit
from app.services.entities import (
    find_duplicate_entities,
    merge_entities,
    resolve_entity,
)
from app.services.serializers import aliases_of, mention_out, relationship_out
from app.services.timeline import record_event

router = APIRouter(prefix="/entities", tags=["entities"])


@router.get("", response_model=Page[EntityOut])
def list_entities(
    q: str | None = Query(default=None, max_length=300),
    type_filter: str | None = Query(default=None, alias="type"),
    include_system: bool = Query(default=False),
    sort: str = Query(default="mentions", pattern="^(mentions|name|recent|confidence)$"),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[EntityOut]:
    query = select(Entity).where(Entity.user_id == user.id)
    count_query = select(func.count()).select_from(Entity).where(Entity.user_id == user.id)
    if not include_system:
        query = query.where(Entity.type.notin_(["Document", "Note"]))
        count_query = count_query.where(Entity.type.notin_(["Document", "Note"]))
    if q:
        needle = f"%{q.strip()}%"
        condition = or_(
            Entity.name.ilike(needle),
            Entity.description.ilike(needle),
            Entity.aliases_json.ilike(needle),
        )
        query = query.where(condition)
        count_query = count_query.where(condition)
    if type_filter:
        query = query.where(Entity.type == type_filter)
        count_query = count_query.where(Entity.type == type_filter)
    total = db.scalar(count_query) or 0
    order = {
        "mentions": (Entity.mention_count.desc(), Entity.name.asc(), Entity.id.asc()),
        "name": (Entity.name.asc(), Entity.id.asc()),
        "recent": (Entity.created_at.desc(), Entity.id.desc()),
        "confidence": (Entity.confidence.desc(), Entity.mention_count.desc(), Entity.id.desc()),
    }[sort]
    rows = db.scalars(query.order_by(*order).offset(offset).limit(limit)).all()
    return Page(
        items=[EntityOut.from_entity(entity) for entity in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/types", response_model=dict)
def entity_types(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    rows = db.execute(
        select(Entity.type, func.count())
        .where(Entity.user_id == user.id)
        .group_by(Entity.type)
    ).all()
    return {"types": dict(rows), "supported": ENTITY_TYPES}


@router.get("/duplicates", response_model=list[DuplicateSuggestion])
def duplicates(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[DuplicateSuggestion]:
    suggestions = find_duplicate_entities(db, user.id)
    return [
        DuplicateSuggestion(
            source=EntityOut.from_entity(item["source"]),
            target=EntityOut.from_entity(item["target"]),
            similarity=item["similarity"],
            reason=item["reason"],
        )
        for item in suggestions
    ]


@router.post("", response_model=EntityOut, status_code=201)
def create_entity(
    payload: EntityCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntityOut:
    if payload.type not in ENTITY_TYPES:
        raise HTTPException(status_code=422, detail=f"Unsupported entity type: {payload.type}")
    existing = db.scalar(
        select(Entity).where(
            Entity.user_id == user.id,
            Entity.normalized_name == normalize_name(payload.name),
            Entity.type == payload.type,
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="An entity with this name and type already exists")
    entity = resolve_entity(
        db,
        user.id,
        payload.name,
        payload.type,
        payload.confidence,
        payload.aliases,
        payload.description,
    )
    db.commit()
    db.refresh(entity)
    GraphService(db).sync_entities([entity])
    audit(db, user.id, "entity.created", "entity", entity.id, {"name": entity.name})
    record_event(
        db, user.id, "entity.created", f"Created entity “{entity.name}”",
        entity.type, "entity", entity.id,
    )
    db.commit()
    return EntityOut.from_entity(entity)


@router.get("/{entity_id}", response_model=EntityDetail)
def get_entity(
    entity_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntityDetail:
    entity = db.scalar(select(Entity).where(Entity.id == entity_id, Entity.user_id == user.id))
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    mentions = db.scalars(
        select(Mention)
        .where(Mention.entity_id == entity.id)
        .order_by(Mention.created_at.desc())
        .limit(100)
    ).all()
    outgoing = db.scalars(
        select(Relationship)
        .where(Relationship.source_id == entity.id, Relationship.user_id == user.id)
        .order_by(Relationship.confidence.desc())
        .limit(200)
    ).all()
    incoming = db.scalars(
        select(Relationship)
        .where(Relationship.target_id == entity.id, Relationship.user_id == user.id)
        .order_by(Relationship.confidence.desc())
        .limit(200)
    ).all()
    node_ids = {rel.target_id for rel in outgoing} | {rel.source_id for rel in incoming}
    nodes = {
        node.id: node
        for node in db.scalars(select(Entity).where(Entity.id.in_(node_ids))).all()
    } if node_ids else {}

    document_ids = {mention.document_id for mention in mentions if mention.document_id}
    note_ids = {mention.note_id for mention in mentions if mention.note_id}
    documents = {
        document.id: document
        for document in db.scalars(
            select(Document).where(Document.id.in_(document_ids), Document.user_id == user.id)
        ).all()
    } if document_ids else {}
    notes = {
        note.id: note
        for note in db.scalars(
            select(Note).where(Note.id.in_(note_ids), Note.user_id == user.id)
        ).all()
    } if note_ids else {}

    base = EntityOut.from_entity(entity)
    return EntityDetail(
        **base.model_dump(),
        mentions=[mention_out(db, mention) for mention in mentions],
        outgoing=[
            relationship_out(rel, entity, nodes.get(rel.target_id)).model_dump()
            for rel in outgoing
        ],
        incoming=[
            relationship_out(rel, nodes.get(rel.source_id), entity).model_dump()
            for rel in incoming
        ],
        documents=[
            {
                "id": document.id,
                "title": document.title,
                "status": document.status,
                "source_type": document.source_type,
            }
            for document in documents.values()
        ],
        notes=[
            {"id": note.id, "title": note.title, "category": note.category}
            for note in notes.values()
        ],
    )


@router.put("/{entity_id}", response_model=EntityOut)
def update_entity(
    entity_id: str,
    payload: EntityUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntityOut:
    entity = db.scalar(select(Entity).where(Entity.id == entity_id, Entity.user_id == user.id))
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    if entity.type in {"Document", "Note"}:
        raise HTTPException(status_code=400, detail="System source nodes cannot be edited here")

    new_name = payload.name.strip() if payload.name else entity.name
    new_type = payload.type or entity.type
    if new_type not in ENTITY_TYPES:
        raise HTTPException(status_code=422, detail=f"Unsupported entity type: {new_type}")
    normalized = normalize_name(new_name)
    if not normalized:
        raise HTTPException(status_code=422, detail="Entity name is empty after normalization")
    conflict = db.scalar(
        select(Entity).where(
            Entity.user_id == user.id,
            Entity.normalized_name == normalized,
            Entity.type == new_type,
            Entity.id != entity.id,
        )
    )
    if conflict:
        raise HTTPException(
            status_code=409,
            detail="Another entity already has this name and type; merge them instead",
        )
    entity.name = new_name[:300]
    entity.normalized_name = normalized
    entity.type = new_type
    if payload.description is not None:
        entity.description = payload.description
    if payload.confidence is not None:
        entity.confidence = payload.confidence
    if payload.aliases is not None:
        entity.aliases_json = json.dumps([alias.strip() for alias in payload.aliases if alias.strip()][:20])
    db.commit()
    db.refresh(entity)
    GraphService(db).sync_entities([entity])
    audit(db, user.id, "entity.updated", "entity", entity.id, {"name": entity.name})
    record_event(
        db, user.id, "entity.updated", f"Updated entity “{entity.name}”",
        entity.type, "entity", entity.id,
    )
    db.commit()
    return EntityOut.from_entity(entity)


@router.delete("/{entity_id}", status_code=204)
def delete_entity(
    entity_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    entity = db.scalar(select(Entity).where(Entity.id == entity_id, Entity.user_id == user.id))
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    if entity.type in {"Document", "Note"}:
        raise HTTPException(
            status_code=400, detail="Delete the source document or note instead of its graph node"
        )
    entity_id_value = entity.id
    entity_name = entity.name
    audit(db, user.id, "entity.deleted", "entity", entity.id, {"name": entity.name})
    record_event(
        db, user.id, "entity.deleted", f"Deleted entity “{entity_name}”",
        entity.type, "entity", entity_id_value,
    )
    db.delete(entity)
    db.commit()
    GraphService(db).delete_entity(entity_id_value)
    return Response(status_code=204)


@router.post("/merge", response_model=EntityOut)
def merge(
    payload: MergeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EntityOut:
    try:
        target = merge_entities(db, user.id, payload.source_id, payload.target_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if payload.keep_name:
        target.name = payload.keep_name.strip()[:300]
        target.normalized_name = normalize_name(target.name)
    db.commit()
    db.refresh(target)
    graph = GraphService(db)
    graph.delete_entity(payload.source_id)
    relationships = db.scalars(
        select(Relationship).where(
            Relationship.user_id == user.id,
            or_(
                Relationship.source_id == target.id,
                Relationship.target_id == target.id,
            ),
        )
    ).all()
    graph.sync_entities([target])
    graph.sync_relationships(list(relationships))
    audit(
        db, user.id, "entity.merged", "entity", target.id,
        {"source_id": payload.source_id, "target_id": target.id},
    )
    record_event(
        db, user.id, "entity.merged", f"Merged entities into “{target.name}”",
        f"Source {payload.source_id} merged into {target.id}", "entity", target.id,
    )
    db.commit()
    return EntityOut.from_entity(target)
