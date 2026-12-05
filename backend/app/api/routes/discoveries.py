from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import Discovery, User
from app.schemas.common import Page
from app.schemas.discovery import (
    AnalyzeResponse,
    DiscoveryActionResponse,
    DiscoveryOut,
)
from app.services.discoveries import (
    accept_discovery,
    analyze_discoveries,
    discovery_out,
    dismiss_discovery,
    list_discoveries,
)

router = APIRouter(prefix="/discoveries", tags=["discoveries"])


@router.get("", response_model=Page[DiscoveryOut])
def get_discoveries(
    kind: str | None = Query(default=None, max_length=60),
    status: str | None = Query(default=None, pattern="^(new|accepted|dismissed)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[DiscoveryOut]:
    items, total = list_discoveries(db, user.id, kind, status, limit, offset)
    return Page(items=items, total=total, limit=limit, offset=offset)


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> AnalyzeResponse:
    return analyze_discoveries(db, user.id)


@router.get("/{discovery_id}", response_model=DiscoveryOut)
def get_discovery(
    discovery_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiscoveryOut:
    discovery = db.scalar(
        select(Discovery).where(
            Discovery.id == discovery_id, Discovery.user_id == user.id
        )
    )
    if not discovery:
        raise HTTPException(status_code=404, detail="Discovery not found")
    return discovery_out(discovery)


@router.post("/{discovery_id}/accept", response_model=DiscoveryActionResponse)
def accept(
    discovery_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiscoveryActionResponse:
    try:
        return accept_discovery(db, user.id, discovery_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{discovery_id}/dismiss", response_model=DiscoveryActionResponse)
def dismiss(
    discovery_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DiscoveryActionResponse:
    try:
        return dismiss_discovery(db, user.id, discovery_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
