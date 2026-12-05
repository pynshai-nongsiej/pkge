from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.graph.neo4j_store import Neo4jGraphStore
from app.graph.store import SQLGraphStore
from app.models import Entity, Relationship
from app.schemas.graph import GraphPath, GraphResponse

logger = get_logger(__name__)


class GraphService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.sql = SQLGraphStore(db)
        self.neo4j = Neo4jGraphStore() if settings.neo4j_uri else None

    def store_name(self) -> str:
        if self.neo4j and self.neo4j.available():
            return "neo4j"
        return "sql"

    def _read(self):  # type: ignore[no-untyped-def]
        if self.neo4j and self.neo4j.available():
            return self.neo4j
        return self.sql

    def get_graph(self, user_id: str, **kwargs) -> GraphResponse:  # type: ignore[no-untyped-def]
        store = self._read()
        if store is self.neo4j:
            try:
                return store.get_graph(user_id, **kwargs)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Neo4j graph read failed; falling back to SQL: %s", exc)
        return self.sql.get_graph(user_id, **kwargs)

    def get_neighbors(self, user_id: str, entity_id: str, **kwargs) -> GraphResponse:  # type: ignore[no-untyped-def]
        store = self._read()
        if store is self.neo4j:
            try:
                return store.get_neighbors(user_id, entity_id, **kwargs)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Neo4j neighbor read failed; falling back to SQL: %s", exc)
        return self.sql.get_neighbors(user_id, entity_id, **kwargs)

    def shortest_path(
        self, user_id: str, source_id: str, target_id: str, max_depth: int = 6
    ) -> GraphPath | None:
        store = self._read()
        if store is self.neo4j:
            try:
                return store.shortest_path(user_id, source_id, target_id, max_depth)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Neo4j path query failed; falling back to SQL: %s", exc)
        return self.sql.shortest_path(user_id, source_id, target_id, max_depth)

    # ---- write-through synchronization -------------------------------------
    def sync_entities(self, entities: list[Entity]) -> None:
        if not self.neo4j or not self.neo4j.available():
            return
        try:
            for entity in entities:
                self.neo4j.upsert_entity(entity)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neo4j entity sync failed: %s", exc)

    def sync_relationships(self, relationships: list[Relationship]) -> None:
        if not self.neo4j or not self.neo4j.available():
            return
        try:
            for rel in relationships:
                self.neo4j.upsert_relationship(rel)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neo4j relationship sync failed: %s", exc)

    def delete_entity(self, entity_id: str) -> None:
        if not self.neo4j or not self.neo4j.available():
            return
        try:
            self.neo4j.delete_entity(entity_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neo4j delete failed: %s", exc)

    def delete_relationship(self, rel_id: str) -> None:
        if not self.neo4j or not self.neo4j.available():
            return
        try:
            self.neo4j.delete_relationship(rel_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Neo4j relationship delete failed: %s", exc)

    def rebuild(self, user_id: str) -> int:
        if not self.neo4j or not self.neo4j.available():
            raise RuntimeError("Neo4j is not configured or unavailable")
        from sqlalchemy import select

        self.neo4j.ensure_schema()
        entities = self.db.scalars(select(Entity).where(Entity.user_id == user_id)).all()
        for entity in entities:
            self.neo4j.upsert_entity(entity)
        relationships = self.db.scalars(
            select(Relationship).where(
                Relationship.user_id == user_id, Relationship.status == "accepted"
            )
        ).all()
        for rel in relationships:
            self.neo4j.upsert_relationship(rel)
        return len(entities) + len(relationships)
