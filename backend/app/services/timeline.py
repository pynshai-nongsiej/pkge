from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import TimelineEvent


def record_event(
    db: Session,
    user_id: str,
    event_type: str,
    title: str,
    description: str = "",
    resource_type: str | None = None,
    resource_id: str | None = None,
    occurred_at: datetime | None = None,
) -> TimelineEvent:
    event = TimelineEvent(
        user_id=user_id,
        event_type=event_type,
        title=title[:500],
        description=description,
        resource_type=resource_type,
        resource_id=resource_id,
        occurred_at=occurred_at,
    )
    db.add(event)
    return event
