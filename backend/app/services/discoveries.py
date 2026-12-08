from __future__ import annotations

import json
import math
import time
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import numpy as np
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.embeddings.provider import cosine_similarity
from app.graph.service import GraphService
from app.models import Chunk, Discovery, Document, Embedding, Entity, Mention, Relationship, as_utc
from app.schemas.discovery import AnalyzeResponse, DiscoveryActionResponse, DiscoveryOut
from app.services.entities import find_duplicate_entities, merge_entities
from app.services.ingestion import _upsert_relationship
from app.services.timeline import record_event

logger = get_logger(__name__)

SYSTEM_TYPES = {"Document", "Note"}


@dataclass
class GraphAnalytics:
    entities: dict[str, Entity] = field(default_factory=dict)
    adjacency: dict[str, set[str]] = field(default_factory=dict)
    degree: dict[str, int] = field(default_factory=dict)
    pagerank: dict[str, float] = field(default_factory=dict)
    betweenness: dict[str, float] = field(default_factory=dict)
    components: list[list[str]] = field(default_factory=list)
    communities: dict[str, int] = field(default_factory=dict)


def compute_analytics(db: Session, user_id: str) -> GraphAnalytics:
    entities = {
        entity.id: entity
        for entity in db.scalars(select(Entity).where(Entity.user_id == user_id)).all()
    }
    relationships = db.scalars(
        select(Relationship).where(
            Relationship.user_id == user_id, Relationship.status == "accepted"
        )
    ).all()
    adjacency: dict[str, set[str]] = {entity_id: set() for entity_id in entities}
    for rel in relationships:
        if rel.source_id in adjacency and rel.target_id in adjacency and rel.source_id != rel.target_id:
            adjacency[rel.source_id].add(rel.target_id)
            adjacency[rel.target_id].add(rel.source_id)

    degree = {node: len(neighbors) for node, neighbors in adjacency.items()}
    count = len(entities)
    pagerank = {node: 1.0 / count for node in entities} if count else {}
    if count:
        damping = 0.85
        for _ in range(20):
            new_rank = {node: (1.0 - damping) / count for node in entities}
            dangling = sum(pagerank[node] for node in entities if not adjacency[node])
            for node in entities:
                neighbors = adjacency[node]
                if not neighbors:
                    continue
                share = damping * pagerank[node] / len(neighbors)
                for neighbor in neighbors:
                    new_rank[neighbor] += share
            if dangling:
                for node in entities:
                    new_rank[node] += damping * dangling / count
            pagerank = new_rank

    # Connected components
    seen: set[str] = set()
    components: list[list[str]] = []
    for node in sorted(entities):
        if node in seen:
            continue
        queue = deque([node])
        seen.add(node)
        component = []
        while queue:
            current = queue.popleft()
            component.append(current)
            for neighbor in adjacency[current]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    queue.append(neighbor)
        components.append(component)
    components.sort(key=len, reverse=True)

    # Label propagation communities
    labels = {node: index for index, node in enumerate(sorted(entities))}
    for _ in range(12):
        changed = False
        for node in sorted(entities):
            if not adjacency[node]:
                continue
            counts = Counter(labels[neighbor] for neighbor in adjacency[node])
            if not counts:
                continue
            best = max(counts.items(), key=lambda item: (item[1], -item[0]))[0]
            if labels[node] != best:
                labels[node] = best
                changed = True
        if not changed:
            break
    # normalize labels to dense ids
    remap: dict[int, int] = {}
    communities: dict[str, int] = {}
    for node in sorted(entities):
        label = labels[node]
        if label not in remap:
            remap[label] = len(remap)
        communities[node] = remap[label]

    # Brandes betweenness centrality on the highest-degree subgraph
    betweenness = {node: 0.0 for node in entities}
    sources = sorted(entities, key=lambda node: degree[node], reverse=True)[:250]
    for source in sources:
        stack: list[str] = []
        predecessors: dict[str, list[str]] = defaultdict(list)
        sigma = {source: 1.0}
        distance = {source: 0}
        queue = deque([source])
        while queue:
            vertex = queue.popleft()
            stack.append(vertex)
            for neighbor in adjacency[vertex]:
                if neighbor not in distance:
                    distance[neighbor] = distance[vertex] + 1
                    queue.append(neighbor)
                if distance[neighbor] == distance[vertex] + 1:
                    sigma[neighbor] = sigma.get(neighbor, 0.0) + sigma[vertex]
                    predecessors[neighbor].append(vertex)
        delta = defaultdict(float)
        while stack:
            vertex = stack.pop()
            for predecessor in predecessors[vertex]:
                if sigma.get(vertex, 0) > 0:
                    delta[predecessor] += (
                        sigma.get(predecessor, 0.0) / sigma[vertex] * (1.0 + delta[vertex])
                    )
            if vertex != source:
                betweenness[vertex] += delta[vertex]
    max_betweenness = max(betweenness.values(), default=0.0)
    if max_betweenness > 0:
        betweenness = {node: value / max_betweenness for node, value in betweenness.items()}

    return GraphAnalytics(
        entities=entities,
        adjacency=adjacency,
        degree=degree,
        pagerank=pagerank,
        betweenness=betweenness,
        components=components,
        communities=communities,
    )


def _similar_documents(db: Session, user_id: str, limit: int = 8) -> list[dict]:
    documents = {
        document.id: document
        for document in db.scalars(select(Document).where(Document.user_id == user_id)).all()
    }
    if len(documents) < 2:
        return []
    chunk_ids = list(
        db.scalars(
            select(Embedding.owner_id).where(
                Embedding.user_id == user_id, Embedding.owner_type == "chunk"
            )
        ).all()
    )
    chunks = {
        chunk.id: chunk
        for chunk in db.scalars(select(Chunk).where(Chunk.id.in_(chunk_ids))).all()
    } if chunk_ids else {}
    vectors: dict[str, list[np.ndarray]] = defaultdict(list)
    for embedding in db.scalars(
        select(Embedding).where(
            Embedding.user_id == user_id, Embedding.owner_type == "chunk"
        ).limit(20_000)
    ).all():
        chunk = chunks.get(embedding.owner_id)
        if not chunk or not chunk.document_id or chunk.document_id not in documents:
            continue
        try:
            vector = np.asarray(json.loads(embedding.vector_json), dtype=np.float32)
        except json.JSONDecodeError:
            continue
        norm = float(np.linalg.norm(vector))
        if norm > 0:
            vectors[chunk.document_id].append(vector / norm)

    centroids = {doc_id: np.mean(items, axis=0) for doc_id, items in vectors.items() if items}
    ids = list(centroids)
    pairs: list[dict] = []
    for index, left in enumerate(ids):
        for right in ids[index + 1 :]:
            a, b = centroids[left], centroids[right]
            denominator = float(np.linalg.norm(a) * np.linalg.norm(b))
            if denominator == 0:
                continue
            score = float(np.dot(a, b) / denominator)
            if score < 0.25:
                continue
            pairs.append(
                {
                    "source_id": left,
                    "target_id": right,
                    "source_title": documents[left].title,
                    "target_title": documents[right].title,
                    "similarity": round(score, 3),
                }
            )
    pairs.sort(key=lambda item: item["similarity"], reverse=True)
    return pairs[:limit]


def analyze_discoveries(db: Session, user_id: str) -> AnalyzeResponse:
    started = time.perf_counter()
    analytics = compute_analytics(db, user_id)
    entities = analytics.entities
    non_system = [entity for entity in entities.values() if entity.type not in SYSTEM_TYPES]
    by_id = {entity.id: entity for entity in entities.values()}

    db.execute(
        delete(Discovery).where(Discovery.user_id == user_id, Discovery.status == "new")
    )
    created: Counter[str] = Counter()

    def add(kind: str, title: str, description: str, payload: dict, score: float) -> None:
        db.add(
            Discovery(
                user_id=user_id,
                kind=kind,
                title=title[:400],
                description=description,
                payload_json=json.dumps(payload),
                score=score,
            )
        )
        created[kind] += 1

    # Important entities (PageRank + degree + betweenness)
    ranked = sorted(
        non_system,
        key=lambda entity: (
            analytics.pagerank.get(entity.id, 0)
            + analytics.degree.get(entity.id, 0) / max(1, len(entities))
        ),
        reverse=True,
    )[:6]
    for entity in ranked:
        add(
            "important_entity",
            f"{entity.name} is a central node",
            f"{entity.name} ({entity.type}) has degree {analytics.degree.get(entity.id, 0)}, "
            f"PageRank {analytics.pagerank.get(entity.id, 0):.4f} and betweenness "
            f"{analytics.betweenness.get(entity.id, 0):.2f}.",
            {
                "entity_id": entity.id,
                "name": entity.name,
                "type": entity.type,
                "degree": analytics.degree.get(entity.id, 0),
                "pagerank": round(analytics.pagerank.get(entity.id, 0), 6),
                "betweenness": round(analytics.betweenness.get(entity.id, 0), 4),
            },
            float(analytics.pagerank.get(entity.id, 0)),
        )

    # Communities
    community_members: dict[int, list[str]] = defaultdict(list)
    for node, label in analytics.communities.items():
        if entities[node].type not in SYSTEM_TYPES:
            community_members[label].append(node)
    communities = sorted(community_members.values(), key=len, reverse=True)
    for members in communities[:5]:
        if len(members) < 3:
            continue
        names = [by_id[node].name for node in members[:8]]
        add(
            "community",
            f"Community of {len(members)} related entities",
            "Frequently connected entities: " + ", ".join(names),
            {
                "entity_ids": members[:30],
                "names": names,
                "size": len(members),
                "algorithm": "label_propagation",
            },
            float(len(members)),
        )

    # Connected components (report multi-node components separately)
    for component in analytics.components[:5]:
        members = [node for node in component if entities[node].type not in SYSTEM_TYPES]
        if len(members) < 2:
            continue
        add(
            "connected_component",
            f"Connected component with {len(members)} entities",
            "This group is reachable through existing relationships: "
            + ", ".join(by_id[node].name for node in members[:8]),
            {"entity_ids": members[:40], "size": len(members), "algorithm": "connected_components"},
            float(len(members)),
        )

    # Isolated nodes
    isolated = [
        entity for entity in non_system if analytics.degree.get(entity.id, 0) == 0
    ][:10]
    for entity in isolated:
        add(
            "isolated_entity",
            f"{entity.name} is isolated",
            f"{entity.name} ({entity.type}) has no relationships. Consider linking it to related "
            "knowledge or reviewing whether its extraction is useful.",
            {"entity_id": entity.id, "name": entity.name, "type": entity.type},
            0.4,
        )

    # Repeated topics
    topics = sorted(
        [entity for entity in non_system if entity.type in {"Concept", "Topic", "Technology"}],
        key=lambda entity: entity.mention_count,
        reverse=True,
    )[:6]
    for entity in topics:
        if entity.mention_count < 2:
            continue
        add(
            "repeated_topic",
            f"Repeated topic: {entity.name}",
            f"{entity.name} appears in {entity.mention_count} extracted mentions and has degree "
            f"{analytics.degree.get(entity.id, 0)}.",
            {
                "entity_id": entity.id,
                "name": entity.name,
                "mention_count": entity.mention_count,
                "degree": analytics.degree.get(entity.id, 0),
            },
            float(entity.mention_count),
        )

    # Emerging topics (created in the last 30 days)
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    emerging = sorted(
        [entity for entity in non_system if (as_utc(entity.created_at) or cutoff) >= cutoff],
        key=lambda entity: (entity.mention_count, entity.created_at),
        reverse=True,
    )[:5]
    for entity in emerging:
        if entity.mention_count < 1:
            continue
        add(
            "emerging_topic",
            f"Emerging: {entity.name}",
            f"{entity.name} was added recently and already has {entity.mention_count} mention(s).",
            {
                "entity_id": entity.id,
                "name": entity.name,
                "created_at": entity.created_at.isoformat(),
                "mention_count": entity.mention_count,
            },
            0.5,
        )

    # Suggested connections via shared neighbors
    excluded = SYSTEM_TYPES
    suggestions: list[dict] = []
    candidate_nodes = [
        node for node in entities if entities[node].type not in excluded
    ]
    for index, left in enumerate(candidate_nodes):
        for right in candidate_nodes[index + 1 :]:
            if right in analytics.adjacency[left]:
                continue
            common = analytics.adjacency[left] & analytics.adjacency[right]
            common = {node for node in common if entities[node].type not in excluded}
            if len(common) < 2:
                continue
            denominator = math.sqrt(
                max(1, analytics.degree[left]) * max(1, analytics.degree[right])
            )
            score = len(common) / denominator
            if score < 0.15:
                continue
            suggestions.append(
                {
                    "source_id": left,
                    "target_id": right,
                    "source_name": entities[left].name,
                    "target_name": entities[right].name,
                    "shared": [entities[node].name for node in list(common)[:5]],
                    "shared_count": len(common),
                    "score": round(score, 3),
                }
            )
    suggestions.sort(key=lambda item: item["score"], reverse=True)
    for suggestion in suggestions[:10]:
        add(
            "suggested_connection",
            f"{suggestion['source_name']} ↔ {suggestion['target_name']}",
            f"These entities are not directly connected but share {suggestion['shared_count']} "
            f"neighbors: {', '.join(suggestion['shared'])}. This is a suggestion, not a verified fact.",
            suggestion,
            suggestion["score"],
        )

    # Missing relationships: co-mentioned in a document without any direct edge
    document_mentions = db.execute(
        select(Mention.document_id, Mention.entity_id, func.count())
        .where(Mention.user_id == user_id, Mention.document_id.is_not(None))
        .group_by(Mention.document_id, Mention.entity_id)
    ).all()
    per_doc: dict[str, list[str]] = defaultdict(list)
    for document_id, entity_id, _ in document_mentions:
        if entity_id in entities and entities[entity_id].type not in excluded:
            per_doc[document_id].append(entity_id)
    missing: list[dict] = []
    seen_pairs: set[tuple[str, str]] = set()
    for document_id, node_ids in per_doc.items():
        unique = list(dict.fromkeys(node_ids))[:25]
        for index, left in enumerate(unique):
            for right in unique[index + 1 :]:
                if right in analytics.adjacency.get(left, set()):
                    continue
                pair = tuple(sorted((left, right)))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                document = db.get(Document, document_id)
                missing.append(
                    {
                        "source_id": left,
                        "target_id": right,
                        "source_name": entities[left].name,
                        "target_name": entities[right].name,
                        "document_id": document_id,
                        "document_title": document.title if document else None,
                        "reason": "co-mentioned without a direct relationship",
                    }
                )
                if len(missing) >= 10:
                    break
            if len(missing) >= 10:
                break
        if len(missing) >= 10:
            break
    for item in missing:
        add(
            "missing_relationship",
            f"Possible missing link: {item['source_name']} → {item['target_name']}",
            f"Both appear in “{item['document_title']}” but no relationship has been extracted. "
            "Verify before creating a link.",
            item,
            0.35,
        )

    # Similar documents
    for pair in _similar_documents(db, user_id):
        add(
            "similar_documents",
            f"Similar documents: {pair['source_title']} ↔ {pair['target_title']}",
            f"Semantic similarity {pair['similarity']:.2f} between the two documents.",
            pair,
            pair["similarity"],
        )

    # Entity merge suggestions (never automatic)
    for suggestion in find_duplicate_entities(db, user_id)[:5]:
        source = suggestion["source"]
        target = suggestion["target"]
        add(
            "entity_merge",
            f"Possible duplicate: {source.name} / {target.name}",
            f"Similarity {suggestion['similarity']:.2f} ({suggestion['reason']}). "
            "Merging requires explicit confirmation.",
            {
                "source_id": source.id,
                "target_id": target.id,
                "source_name": source.name,
                "target_name": target.name,
                "similarity": suggestion["similarity"],
                "reason": suggestion["reason"],
            },
            suggestion["similarity"],
        )

    record_event(
        db, user_id, "discovery.analyzed", "Ran knowledge discovery analysis",
        f"{sum(created.values())} discoveries generated", "discovery", None,
    )
    db.commit()
    return AnalyzeResponse(
        created=sum(created.values()),
        by_kind=dict(created),
        took_ms=round((time.perf_counter() - started) * 1000, 2),
    )


def list_discoveries(
    db: Session, user_id: str, kind: str | None, status: str | None, limit: int, offset: int
) -> tuple[list[DiscoveryOut], int]:
    query = select(Discovery).where(Discovery.user_id == user_id)
    count_query = select(func.count()).select_from(Discovery).where(Discovery.user_id == user_id)
    if kind:
        query = query.where(Discovery.kind == kind)
        count_query = count_query.where(Discovery.kind == kind)
    if status:
        query = query.where(Discovery.status == status)
        count_query = count_query.where(Discovery.status == status)
    total = db.scalar(count_query) or 0
    rows = db.scalars(
        query.order_by(
            Discovery.score.desc(), Discovery.created_at.desc(), Discovery.id.desc()
        )
        .offset(offset)
        .limit(limit)
    ).all()
    return [discovery_out(row) for row in rows], total


def discovery_out(row: Discovery) -> DiscoveryOut:
    try:
        payload = json.loads(row.payload_json or "{}")
    except json.JSONDecodeError:
        payload = {}
    return DiscoveryOut(
        id=row.id,
        kind=row.kind,
        title=row.title,
        description=row.description,
        payload=payload if isinstance(payload, dict) else {},
        status=row.status,
        score=row.score,
        created_at=row.created_at,
    )


def accept_discovery(db: Session, user_id: str, discovery_id: str) -> DiscoveryActionResponse:
    discovery = db.scalar(
        select(Discovery).where(Discovery.id == discovery_id, Discovery.user_id == user_id)
    )
    if not discovery:
        raise LookupError("Discovery not found")
    payload = json.loads(discovery.payload_json or "{}")
    relationship_id = None

    if discovery.kind in {"suggested_connection", "missing_relationship"}:
        source = db.scalar(
            select(Entity).where(
                Entity.id == payload.get("source_id"), Entity.user_id == user_id
            )
        )
        target = db.scalar(
            select(Entity).where(
                Entity.id == payload.get("target_id"), Entity.user_id == user_id
            )
        )
        if not source or not target:
            raise ValueError("The entities in this suggestion no longer exist")
        relationship = _upsert_relationship(
            db,
            user_id,
            source,
            target,
            "RELATED_TO",
            0.75,
            f"User verified discovery: {discovery.description[:500]}",
            status="accepted",
            origin="user_verified",
        )
        relationship_id = relationship.id
        db.flush()
        GraphService(db).sync_entities([source, target])
        GraphService(db).sync_relationships([relationship])
    elif discovery.kind == "entity_merge":
        source = db.scalar(
            select(Entity).where(
                Entity.id == payload.get("source_id"), Entity.user_id == user_id
            )
        )
        target = db.scalar(
            select(Entity).where(
                Entity.id == payload.get("target_id"), Entity.user_id == user_id
            )
        )
        if not source or not target:
            raise ValueError("The entities in this merge suggestion no longer exist")
        source_id = source.id
        target = merge_entities(db, user_id, source.id, target.id)
        db.flush()
        graph = GraphService(db)
        graph.delete_entity(source_id)
        relationships = db.scalars(
            select(Relationship).where(
                Relationship.user_id == user_id,
                or_(
                    Relationship.source_id == target.id,
                    Relationship.target_id == target.id,
                ),
            )
        ).all()
        graph.sync_entities([target])
        graph.sync_relationships(list(relationships))

    discovery.status = "accepted"
    record_event(
        db, user_id, "discovery.accepted", f"Accepted discovery: {discovery.title}",
        discovery.description, "discovery", discovery.id,
    )
    db.commit()
    return DiscoveryActionResponse(
        discovery=discovery_out(discovery),
        relationship_id=relationship_id,
        message="Discovery accepted and any proposed link was created with user verification.",
    )


def dismiss_discovery(db: Session, user_id: str, discovery_id: str) -> DiscoveryActionResponse:
    discovery = db.scalar(
        select(Discovery).where(Discovery.id == discovery_id, Discovery.user_id == user_id)
    )
    if not discovery:
        raise LookupError("Discovery not found")
    discovery.status = "dismissed"
    record_event(
        db, user_id, "discovery.dismissed", f"Dismissed discovery: {discovery.title}",
        "", "discovery", discovery.id,
    )
    db.commit()
    return DiscoveryActionResponse(
        discovery=discovery_out(discovery),
        relationship_id=None,
        message="Discovery dismissed.",
    )
