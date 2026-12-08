from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import Note, NoteRevision, Tag, User
from app.schemas.common import Page
from app.schemas.note import (
    BacklinkOut,
    NoteCreate,
    NoteOut,
    NoteSummary,
    NoteUpdate,
    RevisionOut,
)
from app.services.audit import audit
from app.services.ingestion import (
    create_note,
    delete_note,
    markdown_to_text,
    process_note,
    update_note,
)
from app.services.serializers import note_out, note_summary

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post("", response_model=NoteOut, status_code=201)
def create(
    payload: NoteCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteOut:
    try:
        note = create_note(
            db,
            user.id,
            title=payload.title,
            content_md=payload.content_md,
            category=payload.category,
            tags=payload.tags,
            pinned=payload.pinned,
        )
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Could not process note: {exc}") from exc
    audit(db, user.id, "note.created", "note", note.id, {"title": note.title})
    db.commit()
    return note_out(db, note)


@router.get("", response_model=Page[NoteSummary])
def list_notes(
    q: str | None = Query(default=None, max_length=300),
    tag: str | None = Query(default=None, max_length=80),
    category: str | None = Query(default=None, max_length=120),
    pinned: bool | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[NoteSummary]:
    query = select(Note).where(Note.user_id == user.id)
    count_query = select(func.count(func.distinct(Note.id))).select_from(Note).where(
        Note.user_id == user.id
    )
    if q:
        needle = f"%{q.strip()}%"
        condition = or_(Note.title.ilike(needle), Note.content_md.ilike(needle))
        query = query.where(condition)
        count_query = count_query.where(condition)
    if tag:
        query = query.join(Note.tags).where(Tag.name == tag.lower())
        count_query = count_query.join(Note.tags).where(Tag.name == tag.lower())
    if category:
        query = query.where(Note.category == category)
        count_query = count_query.where(Note.category == category)
    if pinned is not None:
        query = query.where(Note.pinned == pinned)
        count_query = count_query.where(Note.pinned == pinned)
    total = db.scalar(count_query) or 0
    notes = db.scalars(
        query.order_by(Note.pinned.desc(), Note.updated_at.desc(), Note.id.desc())
        .offset(offset)
        .limit(limit)
        .distinct()
    ).all()
    return Page(items=[note_summary(note) for note in notes], total=total, limit=limit, offset=offset)


@router.get("/{note_id}", response_model=NoteOut)
def get_note(
    note_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteOut:
    note = db.scalar(select(Note).where(Note.id == note_id, Note.user_id == user.id))
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return note_out(db, note)


@router.put("/{note_id}", response_model=NoteOut)
def update(
    note_id: str,
    payload: NoteUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteOut:
    note = db.scalar(select(Note).where(Note.id == note_id, Note.user_id == user.id))
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    try:
        note = update_note(
            db,
            note,
            title=payload.title,
            content_md=payload.content_md,
            category=payload.category,
            tags=payload.tags,
            pinned=payload.pinned,
        )
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Could not process note: {exc}") from exc
    audit(db, user.id, "note.updated", "note", note.id, {"title": note.title})
    db.commit()
    return note_out(db, note)


@router.delete("/{note_id}", status_code=204)
def remove(
    note_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    note = db.scalar(select(Note).where(Note.id == note_id, Note.user_id == user.id))
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    audit(db, user.id, "note.deleted", "note", note.id, {"title": note.title})
    delete_note(db, note)
    return Response(status_code=204)


@router.get("/{note_id}/backlinks", response_model=list[BacklinkOut])
def backlinks(
    note_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BacklinkOut]:
    note = db.scalar(select(Note).where(Note.id == note_id, Note.user_id == user.id))
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    return note_out(db, note).backlinks


@router.get("/{note_id}/revisions", response_model=list[RevisionOut])
def revisions(
    note_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RevisionOut]:
    note = db.scalar(select(Note).where(Note.id == note_id, Note.user_id == user.id))
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    rows = db.scalars(
        select(NoteRevision)
        .where(NoteRevision.note_id == note.id)
        .order_by(NoteRevision.created_at.desc())
        .limit(50)
    ).all()
    return [RevisionOut.model_validate(row) for row in rows]


@router.post("/{note_id}/revisions/{revision_id}/restore", response_model=NoteOut)
def restore_revision(
    note_id: str,
    revision_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> NoteOut:
    note = db.scalar(select(Note).where(Note.id == note_id, Note.user_id == user.id))
    if not note:
        raise HTTPException(status_code=404, detail="Note not found")
    revision = db.scalar(
        select(NoteRevision).where(
            NoteRevision.id == revision_id, NoteRevision.note_id == note.id
        )
    )
    if not revision:
        raise HTTPException(status_code=404, detail="Revision not found")
    db.add(NoteRevision(note_id=note.id, title=note.title, content_md=note.content_md))
    note.title = revision.title
    note.content_md = revision.content_md
    note.content_text = markdown_to_text(revision.content_md)
    db.flush()
    process_note(db, note)
    audit(db, user.id, "note.revision_restored", "note", note.id, {"revision_id": revision.id})
    db.commit()
    db.refresh(note)
    return note_out(db, note)
