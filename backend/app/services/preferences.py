from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.models import UserPreference


def get_preferences(db: Session, user_id: str) -> UserPreference:
    preference = db.get(UserPreference, user_id)
    if not preference:
        preference = UserPreference(user_id=user_id)
        db.add(preference)
        db.commit()
        db.refresh(preference)
    return preference


def update_preferences(
    db: Session,
    user_id: str,
    theme: str | None = None,
    default_layout: str | None = None,
    graph_limit: int | None = None,
    settings: dict | None = None,
) -> UserPreference:
    preference = get_preferences(db, user_id)
    if theme is not None:
        preference.theme = theme
    if default_layout is not None:
        preference.default_layout = default_layout
    if graph_limit is not None:
        preference.graph_limit = graph_limit
    if settings is not None:
        preference.settings_json = json.dumps(settings)
    db.commit()
    db.refresh(preference)
    return preference


def preference_dict(preference: UserPreference) -> dict:
    try:
        settings = json.loads(preference.settings_json or "{}")
    except json.JSONDecodeError:
        settings = {}
    return {
        "theme": preference.theme,
        "default_layout": preference.default_layout,
        "graph_limit": preference.graph_limit,
        "settings": settings if isinstance(settings, dict) else {},
    }
