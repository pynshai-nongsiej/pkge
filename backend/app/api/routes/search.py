from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.search import SearchResponse, SemanticSearchRequest
from app.search.service import SearchService

router = APIRouter(prefix="/search", tags=["search"])

MODES = {"keyword", "semantic", "entity", "graph", "hybrid"}


@router.get("", response_model=SearchResponse)
def search(
    q: str = Query(default="", max_length=500),
    mode: str = Query(default="hybrid"),
    limit: int = Query(default=20, ge=1, le=100),
    entity_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SearchResponse:
    if mode not in MODES:
        raise HTTPException(status_code=422, detail=f"Unsupported search mode: {mode}")
    if not q.strip() and not entity_id:
        raise HTTPException(status_code=422, detail="Provide a query or an entity_id")
    if not q.strip() and entity_id:
        mode = "graph"
    return SearchService(db).run(
        user.id, q.strip(), mode=mode, limit=limit, entity_id=entity_id
    )


@router.post("/semantic", response_model=SearchResponse)
def semantic_search(
    payload: SemanticSearchRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SearchResponse:
    return SearchService(db).run(
        user.id,
        payload.query,
        mode="semantic",
        limit=payload.limit,
        entity_id=payload.entity_id,
    )
