from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class DiscoveryOut(ORMModel):
    id: str
    kind: str
    title: str
    description: str
    payload: dict = {}
    status: str
    score: float
    created_at: datetime


class AnalyzeResponse(BaseModel):
    created: int
    by_kind: dict[str, int]
    took_ms: float


class DiscoveryActionResponse(BaseModel):
    discovery: DiscoveryOut
    relationship_id: str | None = None
    message: str
