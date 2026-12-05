from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.embeddings.provider import get_embedder
from app.graph.store import SQLGraphStore
from app.models import (
    Chunk,
    Conversation,
    Discovery,
    Document,
    Entity,
    Note,
    ProcessingJob,
    Relationship,
    Tag,
    TimelineEvent,
)
from app.nlp.spacy_engine import spacy_available
from app.assistant.llm import llm_configured, llm_mode


def _serialize_event(event: TimelineEvent) -> dict:
    return {
        "id": event.id,
        "event_type": event.event_type,
        "resource_type": event.resource_type,
        "resource_id": event.resource_id,
        "title": event.title,
        "description": event.description,
        "occurred_at": event.occurred_at.isoformat() if event.occurred_at else None,
        "created_at": event.created_at.isoformat(),
    }


def get_dashboard(db: Session, user_id: str) -> dict:
    documents = db.scalar(
        select(func.count()).select_from(Document).where(Document.user_id == user_id)
    ) or 0
    notes = db.scalar(
        select(func.count()).select_from(Note).where(Note.user_id == user_id)
    ) or 0
    entities = db.scalar(
        select(func.count())
        .select_from(Entity)
        .where(Entity.user_id == user_id, Entity.type.notin_(["Document", "Note"]))
    ) or 0
    relationships = db.scalar(
        select(func.count())
        .select_from(Relationship)
        .where(Relationship.user_id == user_id, Relationship.status == "accepted")
    ) or 0
    chunks = db.scalar(
        select(func.count()).select_from(Chunk).where(Chunk.user_id == user_id)
    ) or 0
    tags = db.scalar(
        select(func.count()).select_from(Tag).where(Tag.user_id == user_id)
    ) or 0
    conversations = db.scalar(
        select(func.count()).select_from(Conversation).where(Conversation.user_id == user_id)
    ) or 0
    pending_jobs = db.scalar(
        select(func.count())
        .select_from(ProcessingJob)
        .where(
            ProcessingJob.user_id == user_id,
            ProcessingJob.status.in_(["queued", "processing", "retry"]),
        )
    ) or 0

    recent_documents = db.scalars(
        select(Document).where(Document.user_id == user_id).order_by(Document.created_at.desc()).limit(5)
    ).all()
    recent_notes = db.scalars(
        select(Note).where(Note.user_id == user_id).order_by(Note.updated_at.desc()).limit(5)
    ).all()
    activity = db.scalars(
        select(TimelineEvent)
        .where(TimelineEvent.user_id == user_id)
        .order_by(TimelineEvent.created_at.desc())
        .limit(12)
    ).all()
    top_entities = db.scalars(
        select(Entity)
        .where(Entity.user_id == user_id, Entity.type.notin_(["Document", "Note"]))
        .order_by(Entity.mention_count.desc(), Entity.confidence.desc())
        .limit(8)
    ).all()
    discoveries = db.scalars(
        select(Discovery)
        .where(Discovery.user_id == user_id, Discovery.status == "new")
        .order_by(Discovery.score.desc())
        .limit(5)
    ).all()

    start = datetime.now(timezone.utc) - timedelta(days=13)
    growth_documents = db.scalars(
        select(Document).where(Document.user_id == user_id, Document.created_at >= start)
    ).all()
    growth_notes = db.scalars(
        select(Note).where(Note.user_id == user_id, Note.created_at >= start)
    ).all()
    buckets: dict[str, dict] = {}
    for offset in range(14):
        day = (start + timedelta(days=offset)).date().isoformat()
        buckets[day] = {"date": day, "documents": 0, "notes": 0}
    for document in growth_documents:
        day = document.created_at.date().isoformat()
        if day in buckets:
            buckets[day]["documents"] += 1
    for note in growth_notes:
        day = note.created_at.date().isoformat()
        if day in buckets:
            buckets[day]["notes"] += 1

    graph_stats = SQLGraphStore(db).stats(user_id)
    return {
        "counts": {
            "documents": documents,
            "notes": notes,
            "entities": entities,
            "relationships": relationships,
            "chunks": chunks,
            "tags": tags,
            "conversations": conversations,
            "pending_jobs": pending_jobs,
        },
        "recent_documents": [
            {
                "id": document.id,
                "title": document.title,
                "status": document.status,
                "source_type": document.source_type,
                "created_at": document.created_at.isoformat(),
            }
            for document in recent_documents
        ],
        "recent_notes": [
            {
                "id": note.id,
                "title": note.title,
                "category": note.category,
                "updated_at": note.updated_at.isoformat(),
            }
            for note in recent_notes
        ],
        "recent_activity": [_serialize_event(event) for event in activity],
        "top_entities": [
            {
                "id": entity.id,
                "name": entity.name,
                "type": entity.type,
                "mention_count": entity.mention_count,
                "description": entity.description,
            }
            for entity in top_entities
        ],
        "growth": list(buckets.values()),
        "discoveries": [
            {
                "id": discovery.id,
                "kind": discovery.kind,
                "title": discovery.title,
                "description": discovery.description,
                "score": discovery.score,
            }
            for discovery in discoveries
        ],
        "graph": graph_stats,
        "system": {
            "graph_store": "neo4j" if settings.neo4j_uri else "sql",
            "embedding_provider": get_embedder().name,
            "llm_provider": llm_mode(),
            "llm_configured": llm_configured(),
            "spacy_available": spacy_available(),
            "database": "sqlite" if settings.is_sqlite else "postgresql",
        },
    }


def system_info() -> dict:
    return {
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "database": "sqlite" if settings.is_sqlite else "postgresql",
        "graph_store": "neo4j" if settings.neo4j_uri else "sql",
        "embedding_provider": get_embedder().name,
        "embedding_model": settings.embedding_model if settings.embedding_provider == "sentence-transformers" else "hash-ngram",
        "llm_provider": llm_mode(),
        "llm_model": settings.llm_model if settings.llm_provider != "none" else "none",
        "spacy_available": spacy_available(),
        "sentence_transformers_available": _st_available(),
        "background_concurrency": settings.background_concurrency,
        "features": {
            "neo4j": bool(settings.neo4j_uri),
            "redis": bool(settings.redis_url),
            "llm": llm_configured(),
            "sentence_transformers": _st_available(),
            "spacy": spacy_available(),
        },
    }


def _st_available() -> bool:
    try:
        import sentence_transformers  # noqa: F401

        return True
    except ImportError:
        return False
