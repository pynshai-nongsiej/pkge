from __future__ import annotations

from app.database.session import engine
from app.models import (  # noqa: F401  (import registers all tables)
    Base,
    audit,
    chat,
    chunk,
    discovery,
    document,
    embedding,
    entity,
    job,
    note,
    preferences,
    relationship,
    session as session_model,
    tag,
    timeline,
    user,
)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
