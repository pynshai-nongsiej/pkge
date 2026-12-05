from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas.settings import PreferenceOut, PreferenceUpdate, SystemInfo
from app.services.dashboard import system_info
from app.services.preferences import get_preferences, preference_dict, update_preferences

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("/preferences", response_model=PreferenceOut)
def preferences(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> PreferenceOut:
    return PreferenceOut(**preference_dict(get_preferences(db, user.id)))


@router.put("/preferences", response_model=PreferenceOut)
def save_preferences(
    payload: PreferenceUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PreferenceOut:
    preference = update_preferences(
        db,
        user.id,
        theme=payload.theme,
        default_layout=payload.default_layout,
        graph_limit=payload.graph_limit,
        settings=payload.settings,
    )
    return PreferenceOut(**preference_dict(preference))


@router.get("/system", response_model=SystemInfo)
def system() -> SystemInfo:
    return SystemInfo(**system_info())
