from __future__ import annotations

import json
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel

ENTITY_TYPES = [
    "Person", "Organization", "Company", "Location", "Technology", "ProgrammingLanguage",
    "Book", "Event", "Concept", "Topic", "Project", "Date", "Keyword",
]

RELATIONSHIP_TYPES = [
    "RELATED_TO", "MENTIONS", "DISCUSSES", "CREATED", "AUTHORED", "WORKS_AT", "USES",
    "BELONGS_TO", "LOCATED_IN", "PART_OF", "CONNECTED_TO", "DERIVED_FROM", "FOUNDED",
    "ACQUIRED", "KNOWS", "OCCURRED_AT", "DEPENDS_ON", "IS_A",
]


class EntityOut(ORMModel):
    id: str
    name: str
    type: str
    description: str | None = None
    aliases: list[str] = []
    confidence: float
    mention_count: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, entity) -> "EntityOut":  # type: ignore[no-untyped-def]
        try:
            aliases = json.loads(entity.aliases_json or "[]")
        except json.JSONDecodeError:
            aliases = []
        return cls(
            id=entity.id,
            name=entity.name,
            type=entity.type,
            description=entity.description,
            aliases=aliases if isinstance(aliases, list) else [],
            confidence=entity.confidence,
            mention_count=entity.mention_count,
            created_at=entity.created_at,
            updated_at=entity.updated_at,
        )


class EntityCreate(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    type: str
    description: str | None = Field(default=None, max_length=5000)
    aliases: list[str] = []
    confidence: float = Field(default=0.8, ge=0, le=1)


class EntityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=300)
    type: str | None = None
    description: str | None = Field(default=None, max_length=5000)
    aliases: list[str] | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


class MergeRequest(BaseModel):
    source_id: str
    target_id: str
    keep_name: str | None = None


class DuplicateSuggestion(BaseModel):
    source: EntityOut
    target: EntityOut
    similarity: float
    reason: str


class MentionOut(BaseModel):
    id: str
    document_id: str | None = None
    note_id: str | None = None
    evidence: str
    confidence: float
    created_at: datetime
    source_title: str | None = None


class EntityDetail(EntityOut):
    mentions: list[MentionOut] = []
    outgoing: list[dict] = []
    incoming: list[dict] = []
    documents: list[dict] = []
    notes: list[dict] = []
