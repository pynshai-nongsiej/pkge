from __future__ import annotations

from collections import deque

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Entity, Relationship
from app.schemas.graph import GraphEdge, GraphNode, GraphPath, GraphResponse, GraphStats


class GraphStoreError(RuntimeError):
    pass


def node_from_entity(entity: Entity) -> GraphNode:
    return GraphNode(
        id=entity.id,
        name=entity.name,
        type=entity.type,
        description=entity.description,
        confidence=entity.confidence,
        mention_count=entity.mention_count,
    )


def edge_from_relationship(rel: Relationship, source: Entity, target: Entity) -> GraphEdge:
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


class SQLGraphStore:
    """Traversal implementation over the relational source of truth."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def _entities(self, user_id: str, ids: set[str]) -> dict[str, Entity]:
        if not ids:
            return {}
        rows = self.db.scalars(
            select(Entity).where(Entity.user_id == user_id, Entity.id.in_(ids))
        ).all()
        return {row.id: row for row in rows}

    def _edges_between(
        self, user_id: str, ids: set[str], relationship_types: list[str] | None = None
    ) -> list[Relationship]:
        if not ids:
            return []
        query = select(Relationship).where(
            Relationship.user_id == user_id,
            Relationship.status == "accepted",
            Relationship.source_id.in_(ids),
            Relationship.target_id.in_(ids),
        )
        if relationship_types:
            query = query.where(Relationship.type.in_(relationship_types))
        return self.db.scalars(query.limit(4000)).all()

    def get_graph(
        self,
        user_id: str,
        types: list[str] | None = None,
        relationship_types: list[str] | None = None,
        limit: int = 150,
        center: str | None = None,
        depth: int = 1,
        search: str | None = None,
    ) -> GraphResponse:
        types = types or []
        relationship_types = relationship_types or []
        total_nodes = self.db.scalar(
            select(func.count()).select_from(Entity).where(Entity.user_id == user_id)
        ) or 0
        total_edges = self.db.scalar(
            select(func.count()).select_from(Relationship).where(
                Relationship.user_id == user_id, Relationship.status == "accepted"
            )
        ) or 0

        node_ids: list[str] = []
        if center:
            center_entity = self.db.scalar(
                select(Entity).where(Entity.id == center, Entity.user_id == user_id)
            )
            if not center_entity:
                raise GraphStoreError("Center node not found")
            node_ids = self._bfs_ids(user_id, center, depth, limit, types)
        else:
            query = select(Entity).where(Entity.user_id == user_id)
            if types:
                query = query.where(Entity.type.in_(types))
            if search:
                needle = f"%{search}%"
                query = query.where(
                    or_(Entity.name.ilike(needle), Entity.description.ilike(needle))
                )
            rows = self.db.scalars(
                query.order_by(Entity.mention_count.desc(), Entity.created_at.desc()).limit(limit)
            ).all()
            node_ids = [row.id for row in rows]

        node_map = self._entities(user_id, set(node_ids))
        if types and not center:
            node_map = {k: v for k, v in node_map.items() if v.type in types}
        id_set = set(node_map.keys())
        relationships = self._edges_between(user_id, id_set, relationship_types)
        # Keep the graph readable: cap edges relative to the node budget.
        relationships = relationships[: max(limit * 4, 200)]
        edges = [
            edge_from_relationship(rel, node_map[rel.source_id], node_map[rel.target_id])
            for rel in relationships
            if rel.source_id in node_map and rel.target_id in node_map
        ]
        type_counts = dict(
            self.db.execute(
                select(Entity.type, func.count()).where(Entity.user_id == user_id).group_by(Entity.type)
            ).all()
        )
        rel_counts = dict(
            self.db.execute(
                select(Relationship.type, func.count())
                .where(Relationship.user_id == user_id, Relationship.status == "accepted")
                .group_by(Relationship.type)
            ).all()
        )
        return GraphResponse(
            nodes=[node_from_entity(e) for e in node_map.values()],
            edges=edges,
            stats=GraphStats(
                total_nodes=total_nodes,
                total_edges=total_edges,
                returned_nodes=len(node_map),
                returned_edges=len(edges),
                truncated=total_nodes > len(node_map),
                types=type_counts,
                relationship_types=rel_counts,
            ),
        )

    def _bfs_ids(
        self,
        user_id: str,
        center_id: str,
        depth: int,
        limit: int,
        types: list[str] | None = None,
    ) -> list[str]:
        visited = {center_id}
        queue: deque[tuple[str, int]] = deque([(center_id, 0)])
        while queue and len(visited) < limit:
            current, current_depth = queue.popleft()
            if current_depth >= depth:
                continue
            rels = self.db.scalars(
                select(Relationship).where(
                    Relationship.user_id == user_id,
                    Relationship.status == "accepted",
                    or_(Relationship.source_id == current, Relationship.target_id == current),
                ).limit(limit * 3)
            ).all()
            for rel in rels:
                neighbor = rel.target_id if rel.source_id == current else rel.source_id
                if neighbor in visited:
                    continue
                entity = self.db.scalar(
                    select(Entity).where(Entity.id == neighbor, Entity.user_id == user_id)
                )
                if not entity:
                    continue
                if types and entity.type not in types:
                    continue
                visited.add(neighbor)
                queue.append((neighbor, current_depth + 1))
                if len(visited) >= limit:
                    break
        return list(visited)

    def get_neighbors(
        self,
        user_id: str,
        entity_id: str,
        depth: int = 1,
        limit: int = 100,
        types: list[str] | None = None,
        relationship_types: list[str] | None = None,
    ) -> GraphResponse:
        center = self.db.scalar(
            select(Entity).where(Entity.id == entity_id, Entity.user_id == user_id)
        )
        if not center:
            raise GraphStoreError("Entity not found")
        ids = self._bfs_ids(user_id, entity_id, depth, limit, types or [])
        node_map = self._entities(user_id, set(ids))
        relationships = self._edges_between(user_id, set(node_map.keys()), relationship_types or [])
        edges = [
            edge_from_relationship(rel, node_map[rel.source_id], node_map[rel.target_id])
            for rel in relationships
            if rel.source_id in node_map and rel.target_id in node_map
        ]
        total_nodes = self.db.scalar(
            select(func.count()).select_from(Entity).where(Entity.user_id == user_id)
        ) or 0
        return GraphResponse(
            nodes=[node_from_entity(e) for e in node_map.values()],
            edges=edges,
            stats=GraphStats(
                total_nodes=total_nodes,
                total_edges=len(edges),
                returned_nodes=len(node_map),
                returned_edges=len(edges),
                truncated=len(ids) >= limit,
            ),
        )

    def shortest_path(
        self, user_id: str, source_id: str, target_id: str, max_depth: int = 6
    ) -> GraphPath | None:
        if source_id == target_id:
            entity = self.db.scalar(
                select(Entity).where(Entity.id == source_id, Entity.user_id == user_id)
            )
            if not entity:
                return None
            return GraphPath(nodes=[node_from_entity(entity)], edges=[], length=0)

        parents: dict[str, tuple[str | None, Relationship | None]] = {source_id: (None, None)}
        queue: deque[tuple[str, int]] = deque([(source_id, 0)])
        found = False
        while queue and not found:
            current, current_depth = queue.popleft()
            if current_depth >= max_depth:
                continue
            rels = self.db.scalars(
                select(Relationship).where(
                    Relationship.user_id == user_id,
                    Relationship.status == "accepted",
                    or_(Relationship.source_id == current, Relationship.target_id == current),
                ).limit(2000)
            ).all()
            for rel in rels:
                neighbor = rel.target_id if rel.source_id == current else rel.source_id
                if neighbor in parents:
                    continue
                parents[neighbor] = (current, rel)
                if neighbor == target_id:
                    found = True
                    break
                queue.append((neighbor, current_depth + 1))

        if target_id not in parents:
            return None

        path_ids = [target_id]
        path_edges: list[Relationship] = []
        cursor = target_id
        while parents[cursor][0] is not None:
            parent, rel = parents[cursor]
            if rel is not None:
                path_edges.append(rel)
            cursor = parent  # type: ignore[assignment]
            path_ids.append(cursor)
        path_ids.reverse()
        path_edges.reverse()
        node_map = self._entities(user_id, set(path_ids))
        edges = [
            edge_from_relationship(rel, node_map[rel.source_id], node_map[rel.target_id])
            for rel in path_edges
            if rel.source_id in node_map and rel.target_id in node_map
        ]
        return GraphPath(
            nodes=[node_from_entity(node_map[node_id]) for node_id in path_ids if node_id in node_map],
            edges=edges,
            length=len(path_edges),
        )

    def stats(self, user_id: str) -> dict:
        nodes = self.db.scalar(
            select(func.count()).select_from(Entity).where(Entity.user_id == user_id)
        ) or 0
        edges = self.db.scalar(
            select(func.count()).select_from(Relationship).where(
                Relationship.user_id == user_id, Relationship.status == "accepted"
            )
        ) or 0
        by_type = dict(
            self.db.execute(
                select(Entity.type, func.count()).where(Entity.user_id == user_id).group_by(Entity.type)
            ).all()
        )
        by_rel = dict(
            self.db.execute(
                select(Relationship.type, func.count())
                .where(Relationship.user_id == user_id, Relationship.status == "accepted")
                .group_by(Relationship.type)
            ).all()
        )
        return {"nodes": nodes, "edges": edges, "by_type": by_type, "by_relationship": by_rel}
