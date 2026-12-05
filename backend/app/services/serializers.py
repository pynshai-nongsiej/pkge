from __future__ import annotations

import json

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Chunk,
    Document,
    Entity,
    Mention,
    Note,
    NoteLink,
    Relationship,
)
from app.schemas.document import DocumentDetail, DocumentOut, document_metadata
from app.schemas.entity import EntityOut, MentionOut
from app.schemas.note import BacklinkOut, NoteLinkOut, NoteOut, NoteSummary
from app.schemas.relationship import RelationshipOut
from app.schemas.job import JobOut


def document_out(db: Session, document: Document, detail: bool = False) -> DocumentOut | DocumentDetail:
    entity_count = db.scalar(
        select(func.count(func.distinct(Mention.entity_id))).where(
            Mention.document_id == document.id
        )
    ) or 0
    relationship_count = db.scalar(
        select(func.count()).select_from(Relationship).where(
            Relationship.document_id == document.id
        )
    ) or 0
    chunk_count = db.scalar(
        select(func.count()).select_from(Chunk).where(Chunk.document_id == document.id)
    ) or 0
    base = dict(
        id=document.id,
        title=document.title,
        source_type=document.source_type,
        filename=document.filename,
        mime_type=document.mime_type,
        size_bytes=document.size_bytes,
        status=document.status,
        error=document.error,
        summary=document.summary,
        source_url=document.source_url,
        published_at=document.published_at,
        created_at=document.created_at,
        updated_at=document.updated_at,
        processed_at=document.processed_at,
        metadata=document_metadata(document.metadata_json),
        entity_count=entity_count,
        relationship_count=relationship_count,
        chunk_count=chunk_count,
    )
    if not detail:
        return DocumentOut(**base)

    mentions = db.scalars(
        select(Mention).where(Mention.document_id == document.id).limit(500)
    ).all()
    entity_ids = {mention.entity_id for mention in mentions}
    entities = db.scalars(
        select(Entity).where(Entity.id.in_(entity_ids)).order_by(Entity.mention_count.desc())
    ).all() if entity_ids else []
    entity_map = {entity.id: entity for entity in entities}
    relationships = db.scalars(
        select(Relationship).where(Relationship.document_id == document.id).limit(500)
    ).all()
    node_ids = {rel.source_id for rel in relationships} | {rel.target_id for rel in relationships}
    nodes = {
        entity.id: entity
        for entity in db.scalars(select(Entity).where(Entity.id.in_(node_ids))).all()
    } if node_ids else {}
    return DocumentDetail(
        **base,
        entities=[EntityOut.from_entity(entity) for entity in entities],
        relationships=[
            relationship_out(rel, nodes.get(rel.source_id), nodes.get(rel.target_id))
            for rel in relationships
        ],
        text_preview=(document.cleaned_text or "")[:5000],
        note_id=document.note_id,
    )


def relationship_out(
    rel: Relationship, source: Entity | None = None, target: Entity | None = None
) -> RelationshipOut:
    return RelationshipOut(
        id=rel.id,
        source_id=rel.source_id,
        source_name=source.name if source else rel.source_id,
        source_type=source.type if source else "Unknown",
        target_id=rel.target_id,
        target_name=target.name if target else rel.target_id,
        target_type=target.type if target else "Unknown",
        type=rel.type,
        confidence=rel.confidence,
        evidence=rel.evidence,
        document_id=rel.document_id,
        note_id=rel.note_id,
        status=rel.status,
        origin=rel.origin,
        created_at=rel.created_at,
    )


def note_out(db: Session, note: Note) -> NoteOut:
    links = db.scalars(select(NoteLink).where(NoteLink.note_id == note.id)).all()
    backlinks = db.execute(
        select(NoteLink, Note)
        .join(Note, Note.id == NoteLink.note_id)
        .where(NoteLink.target_note_id == note.id)
    ).all()
    return NoteOut(
        id=note.id,
        title=note.title,
        content_md=note.content_md,
        content_text=note.content_text,
        category=note.category,
        pinned=note.pinned,
        tags=[tag.name for tag in note.tags],
        links=[
            NoteLinkOut(id=link.id, target_note_id=link.target_note_id, target_title=link.target_title)
            for link in links
        ],
        backlinks=[
            BacklinkOut(
                note_id=backlink.id,
                title=backlink.title,
                snippet=(backlink.content_text or "")[:180],
            )
            for _, backlink in backlinks
        ],
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


def note_summary(note: Note) -> NoteSummary:
    return NoteSummary(
        id=note.id,
        title=note.title,
        category=note.category,
        pinned=note.pinned,
        tags=[tag.name for tag in note.tags],
        excerpt=(note.content_text or "")[:220],
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


def mention_out(db: Session, mention: Mention) -> MentionOut:
    source_title = None
    if mention.document_id:
        document = db.get(Document, mention.document_id)
        source_title = document.title if document else None
    elif mention.note_id:
        note = db.get(Note, mention.note_id)
        source_title = note.title if note else None
    return MentionOut(
        id=mention.id,
        document_id=mention.document_id,
        note_id=mention.note_id,
        evidence=mention.evidence,
        confidence=mention.confidence,
        created_at=mention.created_at,
        source_title=source_title,
    )


def job_out(job) -> JobOut:  # type: ignore[no-untyped-def]
    try:
        payload = json.loads(job.payload_json or "{}")
    except json.JSONDecodeError:
        payload = {}
    result = None
    if job.result_json:
        try:
            result = json.loads(job.result_json)
        except json.JSONDecodeError:
            result = None
    return JobOut(
        id=job.id,
        type=job.type,
        status=job.status,
        progress=job.progress,
        error=job.error,
        attempts=job.attempts,
        max_attempts=job.max_attempts,
        payload=payload if isinstance(payload, dict) else {},
        result=result if isinstance(result, dict) else None,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
    )


def aliases_of(entity: Entity) -> list[str]:
    try:
        aliases = json.loads(entity.aliases_json or "[]")
        return aliases if isinstance(aliases, list) else []
    except json.JSONDecodeError:
        return []
