from __future__ import annotations

import json

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.embeddings.provider import get_embedder
from app.models import Embedding

logger = get_logger(__name__)


def store_embedding(db: Session, user_id: str, owner_type: str, owner_id: str, text: str) -> Embedding:
    embedder = get_embedder()
    vector = embedder.encode([text])[0]
    existing = db.scalar(
        select(Embedding).where(
            Embedding.owner_type == owner_type, Embedding.owner_id == owner_id
        )
    )
    payload = json.dumps([round(float(v), 6) for v in vector.tolist()])
    if existing:
        existing.model = embedder.name
        existing.dim = embedder.dim
        existing.vector_json = payload
        db.add(existing)
        return existing
    embedding = Embedding(
        user_id=user_id,
        owner_type=owner_type,
        owner_id=owner_id,
        model=embedder.name,
        dim=embedder.dim,
        vector_json=payload,
    )
    db.add(embedding)
    return embedding


def store_embeddings_bulk(
    db: Session, user_id: str, owner_type: str, items: list[tuple[str, str]]
) -> None:
    if not items:
        return
    embedder = get_embedder()
    vectors = embedder.encode([text for _, text in items])
    for (owner_id, _), vector in zip(items, vectors, strict=False):
        existing = db.scalar(
            select(Embedding).where(
                Embedding.owner_type == owner_type, Embedding.owner_id == owner_id
            )
        )
        payload = json.dumps([round(float(v), 6) for v in vector.tolist()])
        if existing:
            existing.model = embedder.name
            existing.dim = embedder.dim
            existing.vector_json = payload
            db.add(existing)
        else:
            db.add(
                Embedding(
                    user_id=user_id,
                    owner_type=owner_type,
                    owner_id=owner_id,
                    model=embedder.name,
                    dim=embedder.dim,
                    vector_json=payload,
                )
            )


def delete_embeddings(db: Session, owner_type: str, owner_ids: list[str]) -> None:
    if not owner_ids:
        return
    db.execute(
        delete(Embedding).where(
            Embedding.owner_type == owner_type, Embedding.owner_id.in_(owner_ids)
        )
    )


def load_user_embeddings(db: Session, user_id: str, owner_type: str) -> list[tuple[Embedding, list[float]]]:
    rows = db.scalars(
        select(Embedding).where(
            Embedding.user_id == user_id, Embedding.owner_type == owner_type
        )
    ).all()
    parsed = []
    for row in rows:
        try:
            vector = json.loads(row.vector_json)
            if isinstance(vector, list):
                parsed.append((row, vector))
        except json.JSONDecodeError:
            logger.warning("Corrupt embedding skipped: %s", row.id)
    return parsed
