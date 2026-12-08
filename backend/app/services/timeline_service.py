from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import TimelineEvent
from app.schemas.timeline import TimelineOut


def _naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def list_timeline(
    db: Session,
    user_id: str,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    event_type: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> tuple[list[TimelineOut], int]:
    query = select(TimelineEvent).where(TimelineEvent.user_id == user_id)
    count_query = select(func.count()).select_from(TimelineEvent).where(
        TimelineEvent.user_id == user_id
    )
    if from_date:
        naive = _naive(from_date)
        query = query.where(TimelineEvent.created_at >= naive)
        count_query = count_query.where(TimelineEvent.created_at >= naive)
    if to_date:
        naive = _naive(to_date)
        query = query.where(TimelineEvent.created_at <= naive)
        count_query = count_query.where(TimelineEvent.created_at <= naive)
    if event_type:
        query = query.where(TimelineEvent.event_type == event_type)
        count_query = count_query.where(TimelineEvent.event_type == event_type)
    total = db.scalar(count_query) or 0
    rows = db.scalars(
        query.order_by(TimelineEvent.created_at.desc(), TimelineEvent.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return [
        TimelineOut(
            id=row.id,
            event_type=row.event_type,
            resource_type=row.resource_type,
            resource_id=row.resource_id,
            title=row.title,
            description=row.description,
            occurred_at=row.occurred_at,
            created_at=row.created_at,
        )
        for row in rows
    ], total
