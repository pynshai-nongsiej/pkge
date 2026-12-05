from __future__ import annotations

from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    id: str
    kind: str  # document | note | entity | chunk
    title: str
    snippet: str = ""
    score: float = 0.0
    document_id: str | None = None
    note_id: str | None = None
    entity_id: str | None = None
    source_type: str | None = None
    metadata: dict = {}


class SearchResponse(BaseModel):
    query: str
    mode: str
    results: list[SearchResult]
    total: int
    took_ms: float
    facets: dict[str, int] = {}


class SemanticSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=20, ge=1, le=100)
    entity_id: str | None = None
