from __future__ import annotations

import json
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel
from app.schemas.entity import EntityOut
from app.schemas.relationship import RelationshipOut


class DocumentOut(ORMModel):
    id: str
    title: str
    source_type: str
    filename: str | None = None
    mime_type: str | None = None
    size_bytes: int
    status: str
    error: str | None = None
    summary: str | None = None
    source_url: str | None = None
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    processed_at: datetime | None = None
    metadata: dict = {}
    entity_count: int = 0
    relationship_count: int = 0
    chunk_count: int = 0


class DocumentDetail(DocumentOut):
    entities: list[EntityOut] = []
    relationships: list[RelationshipOut] = []
    text_preview: str = ""
    note_id: str | None = None


class PasteDocumentRequest(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    text: str = Field(min_length=1, max_length=2_000_000)


class UrlImportRequest(BaseModel):
    url: str = Field(min_length=8, max_length=2000)


class DocumentListQuery(BaseModel):
    status: str | None = None
    source_type: str | None = None


def document_metadata(raw: str | None) -> dict:
    try:
        value = json.loads(raw or "{}")
        return value if isinstance(value, dict) else {}
    except json.JSONDecodeError:
        return {}
