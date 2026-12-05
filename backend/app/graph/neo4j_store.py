from __future__ import annotations

import re
import threading
import time
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.models import Entity, Relationship
from app.schemas.graph import GraphEdge, GraphNode, GraphPath, GraphResponse, GraphStats

logger = get_logger(__name__)


def _safe_label(value: str) -> str:
    label = re.sub(r"[^A-Za-z0-9_]", "", value or "")
    if not label or not label[0].isalpha():
        return "Concept"
    return label[:40]


def _safe_rel_type(value: str) -> str:
    rel = re.sub(r"[^A-Za-z0-9_]", "_", (value or "").upper())
    if not rel or not rel[0].isalpha():
        return "RELATED_TO"
    return rel[:40]


class Neo4jGraphStore:
    """Real Neo4j projection and Cypher traversal backend.

    The relational database remains the source of truth; this store is used
    for graph reads and is synchronized on writes. If Neo4j is unavailable the
    service transparently falls back to SQL traversal.
    """

    def __init__(self) -> None:
        self._driver = None
        self._lock = threading.Lock()
        self._last_failure = 0.0

    def _connect(self):  # type: ignore[no-untyped-def]
        if self._driver is not None:
            return self._driver
        with self._lock:
            if self._driver is not None:
                return self._driver
            try:
                from neo4j import GraphDatabase  # type: ignore
            except ImportError as exc:
                raise RuntimeError("neo4j Python driver is not installed") from exc
            self._driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
                connection_timeout=4,
                max_transaction_retry_time=4,
            )
            return self._driver

    def available(self) -> bool:
        if not settings.neo4j_uri:
            return False
        if time.time() - self._last_failure < 30:
            return False
        try:
            with self._connect().session(database=settings.neo4j_database) as session:
                session.run("RETURN 1").consume()
            return True
        except Exception as exc:  # noqa: BLE001
            self._last_failure = time.time()
            logger.warning("Neo4j unavailable, using SQL graph traversal: %s", exc)
            return False

    def ensure_schema(self) -> None:
        statements = [
            "CREATE CONSTRAINT entity_id IF NOT EXISTS FOR (e:Entity) REQUIRE e.id IS UNIQUE",
            "CREATE INDEX entity_user IF NOT EXISTS FOR (e:Entity) ON (e.user_id)",
            "CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type)",
        ]
        with self._connect().session(database=settings.neo4j_database) as session:
            for statement in statements:
                session.run(statement).consume()

    def upsert_entity(self, entity: Entity) -> None:
        label = _safe_label(entity.type)
        props = {
            "id": entity.id,
            "user_id": entity.user_id,
            "name": entity.name,
            "type": entity.type,
            "description": entity.description or "",
            "confidence": float(entity.confidence),
            "mention_count": int(entity.mention_count),
        }
        query = (
            f"MERGE (n:Entity:`{label}` {{id: $id}}) "
            "SET n += $props"
        )
        with self._connect().session(database=settings.neo4j_database) as session:
            session.run(query, id=entity.id, props=props).consume()

    def delete_entity(self, entity_id: str) -> None:
        with self._connect().session(database=settings.neo4j_database) as session:
            session.run("MATCH (n:Entity {id: $id}) DETACH DELETE n", id=entity_id).consume()

    def upsert_relationship(self, rel: Relationship) -> None:
        rel_type = _safe_rel_type(rel.type)
        props = {
            "id": rel.id,
            "confidence": float(rel.confidence),
            "evidence": rel.evidence or "",
            "document_id": rel.document_id,
            "note_id": rel.note_id,
            "status": rel.status,
            "origin": rel.origin,
        }
        query = (
            "MATCH (a:Entity {id: $source_id}), (b:Entity {id: $target_id}) "
            f"MERGE (a)-[r:`{rel_type}` {{id: $id}}]->(b) "
            "SET r += $props"
        )
        with self._connect().session(database=settings.neo4j_database) as session:
            session.run(
                query,
                source_id=rel.source_id,
                target_id=rel.target_id,
                id=rel.id,
                props=props,
            ).consume()

    def delete_relationship(self, rel_id: str) -> None:
        with self._connect().session(database=settings.neo4j_database) as session:
            session.run("MATCH ()-[r {id: $id}]->() DELETE r", id=rel_id).consume()

    @staticmethod
    def _node(properties: dict[str, Any]) -> GraphNode:
        return GraphNode(
            id=str(properties.get("id")),
            name=str(properties.get("name", "")),
            type=str(properties.get("type", "Concept")),
            description=properties.get("description") or None,
            confidence=float(properties.get("confidence", 0.7)),
            mention_count=int(properties.get("mention_count", 0)),
        )

    @staticmethod
    def _edge(rel, source_id: str, target_id: str) -> GraphEdge:  # type: ignore[no-untyped-def]
        props = dict(rel)
        return GraphEdge(
            id=str(props.get("id")),
            source=source_id,
            target=target_id,
            type=rel.type,
            confidence=float(props.get("confidence", 0.7)),
            evidence=props.get("evidence", ""),
            document_id=props.get("document_id"),
            note_id=props.get("note_id"),
            status=props.get("status", "accepted"),
            origin=props.get("origin", "extracted"),
        )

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
        with self._connect().session(database=settings.neo4j_database) as session:
            total_nodes = session.run(
                "MATCH (n:Entity {user_id: $uid}) RETURN count(n) AS c", uid=user_id
            ).single()["c"]
            total_edges = session.run(
                "MATCH (:Entity {user_id: $uid})-[r]->(:Entity {user_id: $uid}) "
                "WHERE r.status = 'accepted' RETURN count(r) AS c",
                uid=user_id,
            ).single()["c"]

            if center:
                node_ids = self._bfs_ids(session, user_id, center, depth, limit, types)
            else:
                rows = session.run(
                    """
                    MATCH (n:Entity {user_id: $uid})
                    WHERE ($types = [] OR n.type IN $types)
                      AND ($search IS NULL OR toLower(n.name) CONTAINS toLower($search)
                           OR toLower(coalesce(n.description,'')) CONTAINS toLower($search))
                    RETURN n
                    ORDER BY n.mention_count DESC, n.created_at DESC
                    LIMIT $limit
                    """,
                    uid=user_id, types=types, search=search, limit=limit,
                ).data()
                node_ids = [row["n"]["id"] for row in rows]

            if not node_ids:
                return GraphResponse(nodes=[], edges=[], stats=GraphStats(
                    total_nodes=total_nodes, total_edges=total_edges
                ))

            node_rows = session.run(
                "MATCH (n:Entity {user_id: $uid}) WHERE n.id IN $ids RETURN n",
                uid=user_id, ids=node_ids,
            ).data()
            nodes = {row["n"]["id"]: self._node(row["n"]) for row in node_rows}
            edge_rows = session.run(
                """
                MATCH (a:Entity {user_id: $uid})-[r]->(b:Entity {user_id: $uid})
                WHERE a.id IN $ids AND b.id IN $ids AND r.status = 'accepted'
                  AND ($rel_types = [] OR type(r) IN $rel_types)
                RETURN a.id AS source, b.id AS target, r
                LIMIT $edge_limit
                """,
                uid=user_id, ids=node_ids, rel_types=relationship_types,
                edge_limit=max(limit * 4, 200),
            ).data()
            edges = [self._edge(row["r"], row["source"], row["target"]) for row in edge_rows]

        return GraphResponse(
            nodes=list(nodes.values()),
            edges=edges,
            stats=GraphStats(
                total_nodes=total_nodes,
                total_edges=total_edges,
                returned_nodes=len(nodes),
                returned_edges=len(edges),
                truncated=total_nodes > len(nodes),
            ),
        )

    def _bfs_ids(
        self, session, user_id: str, center: str, depth: int, limit: int, types: list[str]
    ) -> list[str]:  # type: ignore[no-untyped-def]
        visited = {center}
        frontier = [center]
        for _ in range(max(1, depth)):
            if not frontier or len(visited) >= limit:
                break
            rows = session.run(
                """
                MATCH (n:Entity {user_id: $uid})-[r]-(m:Entity {user_id: $uid})
                WHERE n.id IN $ids AND r.status = 'accepted'
                  AND ($types = [] OR m.type IN $types)
                RETURN DISTINCT m.id AS id LIMIT $limit
                """,
                uid=user_id, ids=frontier, types=types, limit=limit,
            ).data()
            frontier = []
            for row in rows:
                node_id = row["id"]
                if node_id not in visited:
                    visited.add(node_id)
                    frontier.append(node_id)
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
        return self.get_graph(
            user_id=user_id,
            types=types or [],
            relationship_types=relationship_types or [],
            limit=limit,
            center=entity_id,
            depth=depth,
        )

    def shortest_path(
        self, user_id: str, source_id: str, target_id: str, max_depth: int = 6
    ) -> GraphPath | None:
        depth = max(1, min(int(max_depth), 10))
        query = f"""
            MATCH (a:Entity {{id: $source, user_id: $uid}}),
                  (b:Entity {{id: $target, user_id: $uid}}),
                  p = shortestPath((a)-[*..{depth}]-(b))
            RETURN nodes(p) AS nodes, relationships(p) AS rels LIMIT 1
        """
        with self._connect().session(database=settings.neo4j_database) as session:
            record = session.run(query, source=source_id, target=target_id, uid=user_id).single()
            if not record:
                return None
            nodes = [self._node(dict(node)) for node in record["nodes"]]
            node_lookup = {node.id: node for node in nodes}
            edges: list[GraphEdge] = []
            for rel in record["rels"]:
                try:
                    source = str(dict(rel.start_node).get("id"))
                    target = str(dict(rel.end_node).get("id"))
                except Exception:  # noqa: BLE001
                    continue
                if source in node_lookup and target in node_lookup:
                    edges.append(self._edge(rel, source, target))
        return GraphPath(nodes=nodes, edges=edges, length=len(edges))
