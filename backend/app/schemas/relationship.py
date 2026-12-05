from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.entity import RELATIONSHIP_TYPES


class RelationshipOut(ORMModel):
    id: str
    source_id: str
    source_name: str
    source_type: str
    target_id: str
    target_name: str
    target_type: str
    type: str
    confidence: float
    evidence: str
    document_id: str | None = None
    note_id: str | None = None
    status: str
    origin: str
    created_at: datetime


class RelationshipCreate(BaseModel):
    source_id: str
    target_id: str
    type: str = Field(min_length=2, max_length=40)
    evidence: str = Field(default="Manually linked by user", max_length=2000)
    confidence: float = Field(default=1.0, ge=0, le=1)

    def normalized_type(self) -> str:
        value = self.type.strip().upper().replace(" ", "_")
        if value not in RELATIONSHIP_TYPES:
            raise ValueError(f"Unsupported relationship type: {value}")
        return value


class RelationshipUpdate(BaseModel):
    type: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: str | None = Field(default=None, max_length=2000)
