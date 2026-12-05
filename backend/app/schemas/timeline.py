from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class TimelineOut(ORMModel):
    id: str
    event_type: str
    resource_type: str | None = None
    resource_id: str | None = None
    title: str
    description: str
    occurred_at: datetime | None = None
    created_at: datetime


class DashboardOut(BaseModel):
    counts: dict[str, int]
    recent_documents: list[dict] = []
    recent_notes: list[dict] = []
    recent_activity: list[dict] = []
    top_entities: list[dict] = []
    growth: list[dict] = []
    discoveries: list[dict] = []
    graph: dict = {}
    system: dict = {}
