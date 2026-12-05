from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.common import Page
from app.schemas.timeline import TimelineOut
from app.services.timeline_service import list_timeline

router = APIRouter(prefix="/timeline", tags=["timeline"])


@router.get("", response_model=Page[TimelineOut])
def timeline(
    from_date: datetime | None = Query(default=None, alias="from"),
    to_date: datetime | None = Query(default=None, alias="to"),
    event_type: str | None = Query(default=None, max_length=60),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[TimelineOut]:
    items, total = list_timeline(
        db, user.id, from_date, to_date, event_type, limit, offset
    )
    return Page(items=items, total=total, limit=limit, offset=offset)
