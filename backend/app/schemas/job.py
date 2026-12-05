from __future__ import annotations

from datetime import datetime

from app.schemas.common import ORMModel


class JobOut(ORMModel):
    id: str
    type: str
    status: str
    progress: int
    error: str | None = None
    attempts: int
    max_attempts: int
    payload: dict = {}
    result: dict | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
