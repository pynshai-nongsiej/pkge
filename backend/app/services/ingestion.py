from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.embeddings.service import delete_embeddings, store_embeddings_bulk
from app.graph.service import GraphService
from app.ingestion.chunking import chunk_text
from app.models import (
    Chunk,
    Document,
    Embedding,
    Entity,
    Mention,
    Note,
    NoteLink,
    NoteRevision,
    Relationship,
    Tag,
)
from app.nlp import extract_knowledge, normalize_text
from app.nlp.normalize import normalize_name, summarize_text
from app.services.entities import ensure_source_entity, record_mention, resolve_entity
from app.services.jobs import enqueue_job, process_job_sync
from app.services.timeline import record_event

logger = get_logger(__name__)

WIKILINK_RE = re.compile(r"\[\[([^\[\]\n]{1,200})\]\]")


class DuplicateDocument(ValueError):
    def __init__(self, document_id: str) -> None:
        super().__init__("This document has already been imported")
        self.document_id = document_id


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def markdown_to_text(markdown: str) -> str:
    text = markdown or ""
    text = re.sub(r"```.*?```", " ", text, flags=re.DOTALL)
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = WIKILINK_RE.sub(r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*\d+\.\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_~>|]", " ", text)
    return normalize_text(text)


def _clear_source_artifacts(
    db: Session, document_id: str | None = None, note_id: str | None = None
) -> set[str]:
    condition = (
        Chunk.document_id == document_id if document_id else Chunk.note_id == note_id
    )
    chunk_ids = list(db.scalars(select(Chunk.id).where(condition)).all())
    mention_condition = (
        Mention.document_id == document_id if document_id else Mention.note_id == note_id
    )
    affected_entities = set(db.scalars(select(Mention.entity_id).where(mention_condition)).all())
    rel_condition = (
        Relationship.document_id == document_id
        if document_id
        else Relationship.note_id == note_id
    )
    db.execute(delete(Mention).where(mention_condition))
    db.execute(delete(Relationship).where(rel_condition))
    if chunk_ids:
        db.execute(
            delete(Embedding).where(
                Embedding.owner_type == "chunk", Embedding.owner_id.in_(chunk_ids)
            )
        )
    db.execute(delete(Chunk).where(condition))
    db.flush()
    for entity_id in affected_entities:
        entity = db.get(Entity, entity_id)
        if entity:
            entity.mention_count = (
                db.scalar(
                    select(func.count()).select_from(Mention).where(Mention.entity_id == entity_id)
                )
                or 0
            )
    return affected_entities


def _upsert_relationship(
    db: Session,
    user_id: str,
    source: Entity,
    target: Entity,
    rel_type: str,
    confidence: float,
    evidence: str,
    document_id: str | None = None,
    note_id: str | None = None,
    status: str = "accepted",
    origin: str = "extracted",
) -> Relationship:
    query = select(Relationship).where(
        Relationship.user_id == user_id,
        Relationship.source_id == source.id,
        Relationship.target_id == target.id,
        Relationship.type == rel_type,
    )
    query = query.where(
        Relationship.document_id == document_id if document_id else Relationship.document_id.is_(None)
    )
    query = query.where(
        Relationship.note_id == note_id if note_id else Relationship.note_id.is_(None)
    )
    existing = db.scalar(query)
    if existing:
        existing.confidence = max(existing.confidence, confidence)
        if evidence and evidence not in existing.evidence:
            existing.evidence = f"{existing.evidence} | {evidence}"[:4000]
        if status == "accepted":
            existing.status = "accepted"
        return existing
    relationship = Relationship(
        user_id=user_id,
        source_id=source.id,
        target_id=target.id,
        type=rel_type,
        confidence=confidence,
        evidence=evidence[:4000],
        document_id=document_id,
        note_id=note_id,
        status=status,
        origin=origin,
    )
    db.add(relationship)
    db.flush()
    return relationship


def _process_text_source(
    db: Session,
    user_id: str,
    text: str,
    source_entity: Entity,
    document_id: str | None = None,
    note_id: str | None = None,
) -> dict:
    result = extract_knowledge(text)
    chunks = chunk_text(text)
    chunk_models: list[Chunk] = []
    for position, chunk in enumerate(chunks):
        model = Chunk(
            user_id=user_id,
            document_id=document_id,
            note_id=note_id,
            position=position,
            text=chunk,
            token_count=len(chunk.split()),
        )
        db.add(model)
        chunk_models.append(model)
    db.flush()
    store_embeddings_bulk(
        db, user_id, "chunk", [(chunk.id, chunk.text) for chunk in chunk_models]
    )

    touched_entities: dict[str, Entity] = {}
    entity_lookup: dict[tuple[str, str], Entity] = {}
    mentioned: set[str] = set()
    relationships: list[Relationship] = []

    for extracted in result.entities:
        entity = resolve_entity(
            db,
            user_id,
            extracted.name,
            extracted.type,
            extracted.confidence,
            extracted.aliases,
            extracted.evidence,
        )
        touched_entities[entity.id] = entity
        entity_lookup[(normalize_name(extracted.name), extracted.type)] = entity
        if entity.id not in mentioned:
            record_mention(
                db,
                entity,
                user_id,
                extracted.evidence,
                extracted.confidence,
                document_id=document_id,
                note_id=note_id,
                chunk_id=chunk_models[0].id if chunk_models else None,
            )
            mentioned.add(entity.id)
            if entity.id != source_entity.id:
                relationships.append(
                    _upsert_relationship(
                        db, user_id, source_entity, entity, "MENTIONS",
                        min(0.95, extracted.confidence + 0.05), extracted.evidence,
                        document_id=document_id, note_id=note_id,
                    )
                )

    # Concepts explicitly discussed (a semantic subset of MENTIONS).
    concepts = [
        extracted
        for extracted in result.entities
        if extracted.type in {"Concept", "Topic", "Technology", "Keyword"}
    ][:10]
    for extracted in concepts:
        entity = entity_lookup.get((normalize_name(extracted.name), extracted.type))
        if not entity:
            continue
        relationships.append(
            _upsert_relationship(
                db, user_id, source_entity, entity, "DISCUSSES",
                max(0.55, extracted.confidence - 0.05), extracted.evidence,
                document_id=document_id, note_id=note_id,
            )
        )

    for extracted_rel in result.relationships:
        source = resolve_entity(
            db, user_id, extracted_rel.source_name, extracted_rel.source_type, 0.7
        )
        target = resolve_entity(
            db, user_id, extracted_rel.target_name, extracted_rel.target_type, 0.7
        )
        touched_entities[source.id] = source
        touched_entities[target.id] = target
        if source.id == target.id:
            continue
        relationships.append(
            _upsert_relationship(
                db, user_id, source, target, extracted_rel.type,
                extracted_rel.confidence, extracted_rel.evidence,
                document_id=document_id, note_id=note_id,
            )
        )

    entity_embedding_items = []
    for entity in touched_entities.values():
        aliases = entity.aliases_json or ""
        entity_embedding_items.append(
            (entity.id, f"{entity.name}. Type: {entity.type}. {entity.description or ''} {aliases}")
        )
    store_embeddings_bulk(db, user_id, "entity", entity_embedding_items)

    summary = result.summary or summarize_text(text, [e.name for e in result.entities])
    if summary:
        source_entity.description = summary[:5000]

    return {
        "summary": summary,
        "keywords": result.keywords,
        "entity_count": len(touched_entities),
        "relationship_count": len(relationships),
        "chunk_count": len(chunk_models),
        "entities": list(touched_entities.values()),
        "relationships": relationships,
        "source_entity": source_entity,
    }


def process_document(db: Session, document_id: str) -> dict:
    document = db.get(Document, document_id)
    if not document:
        raise LookupError("Document not found")
    if document.status == "processing":
        # Idempotent guard for accidental duplicate execution.
        logger.info("Document %s is already processing", document_id)
        return {"status": "already_processing"}

    document.status = "processing"
    document.error = None
    db.commit()

    try:
        text = document.cleaned_text or document.raw_text
        _clear_source_artifacts(db, document_id=document.id)
        source_entity = ensure_source_entity(
            db, document.user_id, "Document", document.id, document.title
        )
        stats = _process_text_source(
            db, document.user_id, text, source_entity, document_id=document.id
        )
        document.summary = stats["summary"]
        document.status = "ready"
        document.processed_at = datetime.now(timezone.utc)
        metadata = {}
        try:
            metadata = json.loads(document.metadata_json or "{}")
        except json.JSONDecodeError:
            metadata = {}
        metadata["keywords"] = stats["keywords"]
        metadata["entity_count"] = stats["entity_count"]
        metadata["relationship_count"] = stats["relationship_count"]
        document.metadata_json = json.dumps(metadata)
        record_event(
            db, document.user_id, "document.processed", f"Processed “{document.title}”",
            f"{stats['entity_count']} entities, {stats['relationship_count']} relationships",
            "document", document.id, document.published_at,
        )
        db.commit()

        graph = GraphService(db)
        entities = [source_entity, *stats["entities"]]
        graph.sync_entities(entities)
        graph.sync_relationships(stats["relationships"])
        return {
            "document_id": document.id,
            "status": "ready",
            "entity_count": stats["entity_count"],
            "relationship_count": stats["relationship_count"],
            "chunk_count": stats["chunk_count"],
        }
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        document = db.get(Document, document_id)
        if document:
            document.status = "failed"
            document.error = f"{type(exc).__name__}: {exc}"[:4000]
            db.commit()
        raise


def create_document(
    db: Session,
    user_id: str,
    title: str,
    text: str,
    source_type: str = "paste",
    filename: str | None = None,
    mime_type: str | None = None,
    size_bytes: int = 0,
    source_url: str | None = None,
    published_at: datetime | None = None,
    metadata: dict | None = None,
) -> tuple[Document, object]:
    cleaned = normalize_text(text)
    if not cleaned:
        raise ValueError("Document contains no readable text")
    digest = content_hash(cleaned)
    existing = db.scalar(
        select(Document).where(Document.user_id == user_id, Document.content_hash == digest)
    )
    if existing:
        raise DuplicateDocument(existing.id)

    document = Document(
        user_id=user_id,
        title=title.strip()[:500] or "Untitled document",
        source_type=source_type,
        filename=filename,
        mime_type=mime_type,
        size_bytes=size_bytes,
        content_hash=digest,
        raw_text=cleaned,
        cleaned_text=cleaned,
        source_url=source_url,
        published_at=published_at,
        metadata_json=json.dumps(metadata or {}),
        status="pending",
    )
    db.add(document)
    db.flush()
    job = enqueue_job(db, user_id, "ingest_document", {"document_id": document.id})
    record_event(
        db, user_id, "document.added", f"Added “{document.title}”",
        f"Source: {source_type}", "document", document.id, published_at,
    )
    db.commit()

    if settings.sync_processing:
        process_job_sync(job.id)
        db.expire_all()
        document = db.get(Document, document.id)  # type: ignore[assignment]
        job = db.get(type(job), job.id)  # type: ignore[assignment]
    return document, job


def process_note(db: Session, note: Note) -> dict:
    text = note.content_text or markdown_to_text(note.content_md)
    note.content_text = text
    _clear_source_artifacts(db, note_id=note.id)

    db.execute(delete(NoteLink).where(NoteLink.note_id == note.id))
    link_titles = list(dict.fromkeys(WIKILINK_RE.findall(note.content_md or "")))
    linked_notes: list[Note] = []
    for target_title in link_titles[:50]:
        target = db.scalar(
            select(Note).where(
                Note.user_id == note.user_id,
                func.lower(Note.title) == target_title.strip().lower(),
                Note.id != note.id,
            )
        )
        db.add(
            NoteLink(
                note_id=note.id,
                target_note_id=target.id if target else None,
                target_title=target_title.strip()[:500],
            )
        )
        if target:
            linked_notes.append(target)

    source_entity = ensure_source_entity(
        db, note.user_id, "Note", note.id, note.title, text[:400]
    )
    stats = _process_text_source(
        db, note.user_id, text, source_entity, note_id=note.id
    )
    relationships = list(stats["relationships"])
    for target in linked_notes:
        target_entity = ensure_source_entity(
            db, note.user_id, "Note", target.id, target.title, target.content_text[:400]
        )
        relationships.append(
            _upsert_relationship(
                db, note.user_id, source_entity, target_entity, "CONNECTED_TO", 1.0,
                f"Explicit wiki-link to “{target.title}”", note_id=note.id, origin="manual",
            )
        )
    note.updated_at = datetime.now(timezone.utc)
    record_event(
        db, note.user_id, "note.updated", f"Updated note “{note.title}”",
        f"{stats['entity_count']} entities extracted", "note", note.id,
    )
    db.commit()

    graph = GraphService(db)
    graph.sync_entities([source_entity, *stats["entities"]])
    graph.sync_relationships(relationships)
    return {
        "note_id": note.id,
        "entity_count": stats["entity_count"],
        "relationship_count": len(relationships),
        "chunk_count": stats["chunk_count"],
    }


def process_note_by_id(db: Session, note_id: str) -> dict:
    note = db.get(Note, note_id)
    if not note:
        raise LookupError("Note not found")
    return process_note(db, note)


def get_or_create_tags(db: Session, user_id: str, names: list[str]) -> list[Tag]:
    tags: list[Tag] = []
    for name in names[:20]:
        name = name.strip().lower()[:80]
        if not name:
            continue
        tag = db.scalar(select(Tag).where(Tag.user_id == user_id, Tag.name == name))
        if not tag:
            tag = Tag(user_id=user_id, name=name)
            db.add(tag)
            db.flush()
        tags.append(tag)
    return tags


def create_note(
    db: Session,
    user_id: str,
    title: str,
    content_md: str,
    category: str | None = None,
    tags: list[str] | None = None,
    pinned: bool = False,
) -> Note:
    note = Note(
        user_id=user_id,
        title=title.strip()[:500],
        content_md=content_md,
        content_text=markdown_to_text(content_md),
        category=category,
        pinned=pinned,
    )
    note.tags = get_or_create_tags(db, user_id, tags or [])
    db.add(note)
    db.flush()
    record_event(
        db, user_id, "note.created", f"Created note “{note.title}”",
        "New knowledge note", "note", note.id,
    )
    db.commit()
    process_note(db, note)
    db.refresh(note)
    return note


def update_note(
    db: Session,
    note: Note,
    title: str | None = None,
    content_md: str | None = None,
    category: str | None = None,
    tags: list[str] | None = None,
    pinned: bool | None = None,
) -> Note:
    if content_md is not None and content_md != note.content_md:
        db.add(
            NoteRevision(note_id=note.id, title=note.title, content_md=note.content_md)
        )
        note.content_md = content_md
        note.content_text = markdown_to_text(content_md)
    if title is not None:
        note.title = title.strip()[:500]
    if category is not None:
        note.category = category
    if pinned is not None:
        note.pinned = pinned
    if tags is not None:
        note.tags = get_or_create_tags(db, note.user_id, tags)
    db.flush()
    process_note(db, note)
    db.refresh(note)
    return note


def delete_document(db: Session, document: Document) -> None:
    affected = set(
        db.scalars(select(Mention.entity_id).where(Mention.document_id == document.id)).all()
    )
    source_entity = db.scalar(
        select(Entity).where(Entity.document_id == document.id, Entity.type == "Document")
    )
    source_entity_id = source_entity.id if source_entity else None
    stored_path = None
    try:
        metadata = json.loads(document.metadata_json or "{}")
        stored_path = metadata.get("stored_path")
    except json.JSONDecodeError:
        pass
    chunk_ids = list(db.scalars(select(Chunk.id).where(Chunk.document_id == document.id)).all())
    if chunk_ids:
        db.execute(
            delete(Embedding).where(
                Embedding.owner_type == "chunk", Embedding.owner_id.in_(chunk_ids)
            )
        )
    title = document.title
    document_id = document.id
    db.delete(document)
    db.flush()
    for entity_id in affected:
        entity = db.get(Entity, entity_id)
        if entity:
            entity.mention_count = (
                db.scalar(
                    select(func.count()).select_from(Mention).where(Mention.entity_id == entity_id)
                )
                or 0
            )
    record_event(
        db, document.user_id, "document.deleted", f"Deleted “{title}”",
        "Document and extracted links removed", "document", document_id,
    )
    db.commit()
    if stored_path:
        try:
            Path(stored_path).unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not remove stored upload %s", stored_path)
    if source_entity_id:
        GraphService(db).delete_entity(source_entity_id)


def delete_note(db: Session, note: Note) -> None:
    affected = set(db.scalars(select(Mention.entity_id).where(Mention.note_id == note.id)).all())
    source_entity = db.scalar(
        select(Entity).where(Entity.note_id == note.id, Entity.type == "Note")
    )
    source_entity_id = source_entity.id if source_entity else None
    chunk_ids = list(db.scalars(select(Chunk.id).where(Chunk.note_id == note.id)).all())
    if chunk_ids:
        db.execute(
            delete(Embedding).where(
                Embedding.owner_type == "chunk", Embedding.owner_id.in_(chunk_ids)
            )
        )
    title = note.title
    note_id = note.id
    db.delete(note)
    db.flush()
    for entity_id in affected:
        entity = db.get(Entity, entity_id)
        if entity:
            entity.mention_count = (
                db.scalar(
                    select(func.count()).select_from(Mention).where(Mention.entity_id == entity_id)
                )
                or 0
            )
    record_event(
        db, note.user_id, "note.deleted", f"Deleted note “{title}”",
        "Note and extracted links removed", "note", note_id,
    )
    db.commit()
    if source_entity_id:
        GraphService(db).delete_entity(source_entity_id)


def reindex_document(db: Session, document: Document) -> object:
    document.status = "pending"
    document.error = None
    job = enqueue_job(db, document.user_id, "reindex_document", {"document_id": document.id})
    record_event(
        db, document.user_id, "document.reindexed", f"Reindexing “{document.title}”",
        "Incremental reprocessing requested", "document", document.id,
    )
    db.commit()
    if settings.sync_processing:
        process_job_sync(job.id)
        db.expire_all()
        document = db.get(Document, document.id)  # type: ignore[assignment]
        job = db.get(type(job), job.id)  # type: ignore[assignment]
    return job
