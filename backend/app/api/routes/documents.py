from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.database.session import get_db
from app.ingestion.extractors import ExtractionError, extract_file
from app.ingestion.url_fetch import UrlImportError, fetch_url
from app.models import Document, User
from app.schemas.common import Page
from app.schemas.document import (
    DocumentDetail,
    DocumentOut,
    PasteDocumentRequest,
    UrlImportRequest,
)
from app.schemas.job import JobOut
from app.services.audit import audit
from app.services.ingestion import (
    DuplicateDocument,
    create_document,
    delete_document,
    reindex_document,
)
from app.services.serializers import document_out, job_out
from app.services.timeline import record_event

router = APIRouter(prefix="/documents", tags=["documents"])


def _store_upload(filename: str, data: bytes) -> Path:
    suffix = Path(filename).suffix.lower()
    target = settings.storage_dir / f"{uuid.uuid4().hex}{suffix}"
    target.write_bytes(data)
    return target


@router.post("/upload")
async def upload_documents(
    request: Request,
    files: list[UploadFile] = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not files:
        raise HTTPException(status_code=422, detail="No files were provided")
    if len(files) > 20:
        raise HTTPException(status_code=422, detail="Upload at most 20 files at a time")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    documents: list[dict] = []
    errors: list[dict] = []

    for upload in files:
        filename = upload.filename or "untitled.txt"
        try:
            data = await upload.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise ExtractionError(f"File exceeds the {settings.max_upload_mb} MB limit")
            if not data:
                raise ExtractionError("Uploaded file is empty")
            extracted = extract_file(filename, data)
            stored_path = _store_upload(filename, data)
            try:
                document, job = create_document(
                    db,
                    user.id,
                    title=extracted.title,
                    text=extracted.text,
                    source_type="upload",
                    filename=filename,
                    mime_type=upload.content_type,
                    size_bytes=len(data),
                    metadata={
                        **extracted.metadata,
                        "stored_path": str(stored_path),
                        "original_filename": filename,
                    },
                )
            except DuplicateDocument as exc:
                stored_path.unlink(missing_ok=True)
                errors.append(
                    {
                        "filename": filename,
                        "error": "Duplicate document",
                        "existing_document_id": exc.document_id,
                    }
                )
                continue
            except Exception:
                stored_path.unlink(missing_ok=True)
                raise
            audit(
                db, user.id, "document.uploaded", "document", document.id,
                {"filename": filename, "size": len(data)},
                request.client.host if request.client else None,
            )
            db.commit()
            documents.append(
                {
                    "document": document_out(db, document).model_dump(),
                    "job": job_out(job).model_dump(),
                }
            )
        except (ExtractionError, ValueError) as exc:
            errors.append({"filename": filename, "error": str(exc)})
        finally:
            await upload.close()

    return {"documents": documents, "errors": errors}


@router.post("/paste", response_model=dict)
def paste_document(
    payload: PasteDocumentRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        document, job = create_document(
            db, user.id, payload.title, payload.text, source_type="paste"
        )
    except DuplicateDocument as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": "This text has already been imported", "document_id": exc.document_id},
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    audit(
        db, user.id, "document.pasted", "document", document.id,
        {"title": document.title}, request.client.host if request.client else None,
    )
    db.commit()
    return {
        "document": document_out(db, document).model_dump(),
        "job": job_out(job).model_dump(),
    }


@router.post("/url", response_model=dict)
def import_url(
    payload: UrlImportRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        final_url, title, text = fetch_url(payload.url)
    except UrlImportError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        document, job = create_document(
            db,
            user.id,
            title=title,
            text=text,
            source_type="url",
            source_url=final_url,
            metadata={"imported_from": final_url},
        )
    except DuplicateDocument as exc:
        raise HTTPException(
            status_code=409,
            detail={"message": "This web page has already been imported", "document_id": exc.document_id},
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    audit(
        db, user.id, "document.url_imported", "document", document.id,
        {"url": final_url}, request.client.host if request.client else None,
    )
    db.commit()
    return {
        "document": document_out(db, document).model_dump(),
        "job": job_out(job).model_dump(),
    }


@router.get("", response_model=Page[DocumentOut])
def list_documents(
    q: str | None = Query(default=None, max_length=300),
    status_filter: str | None = Query(default=None, alias="status"),
    source_type: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[DocumentOut]:
    query = select(Document).where(Document.user_id == user.id)
    count_query = select(func.count()).select_from(Document).where(Document.user_id == user.id)
    if q:
        needle = f"%{q.strip()}%"
        condition = or_(Document.title.ilike(needle), Document.cleaned_text.ilike(needle))
        query = query.where(condition)
        count_query = count_query.where(condition)
    if status_filter:
        query = query.where(Document.status == status_filter)
        count_query = count_query.where(Document.status == status_filter)
    if source_type:
        query = query.where(Document.source_type == source_type)
        count_query = count_query.where(Document.source_type == source_type)
    total = db.scalar(count_query) or 0
    documents = db.scalars(
        query.order_by(Document.created_at.desc(), Document.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return Page(
        items=[document_out(db, document) for document in documents],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentDetail:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    return document_out(db, document, detail=True)  # type: ignore[return-value]


@router.delete("/{document_id}", status_code=204)
def remove_document(
    document_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    audit(
        db, user.id, "document.deleted", "document", document.id,
        {"title": document.title}, request.client.host if request.client else None,
    )
    delete_document(db, document)
    return Response(status_code=204)


@router.post("/{document_id}/reindex", response_model=JobOut)
def reindex(
    document_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobOut:
    document = db.scalar(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    if not document:
        raise HTTPException(status_code=404, detail="Document not found")
    job = reindex_document(db, document)
    audit(db, user.id, "document.reindex_requested", "document", document.id)
    db.commit()
    return job_out(job)
