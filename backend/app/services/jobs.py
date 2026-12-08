from __future__ import annotations

import json
import traceback
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.database.session import SessionLocal
from app.models import Document, ProcessingJob

logger = get_logger(__name__)


def enqueue_job(
    db: Session,
    user_id: str,
    job_type: str,
    payload: dict,
    max_attempts: int | None = None,
) -> ProcessingJob:
    job = ProcessingJob(
        user_id=user_id,
        type=job_type,
        payload_json=json.dumps(payload),
        max_attempts=max_attempts or settings.job_max_attempts,
    )
    db.add(job)
    db.flush()
    return job


def _dispatch(db: Session, job: ProcessingJob) -> dict:
    payload = json.loads(job.payload_json or "{}")
    if job.type in {"ingest_document", "reindex_document"}:
        from app.services.ingestion import process_document

        return process_document(db, payload["document_id"])
    if job.type == "process_note":
        from app.services.ingestion import process_note_by_id

        return process_note_by_id(db, payload["note_id"])
    if job.type == "analyze_discoveries":
        from app.services.discoveries import analyze_discoveries

        result = analyze_discoveries(db, job.user_id)
        return {"created": result.created, "by_kind": result.by_kind}
    raise ValueError(f"Unknown job type: {job.type}")


def _mark_failed(db: Session, job: ProcessingJob, exc: Exception) -> None:
    job.error = f"{type(exc).__name__}: {exc}"[:4000]
    payload = json.loads(job.payload_json or "{}")
    if job.attempts < job.max_attempts:
        job.status = "retry"
        job.scheduled_at = datetime.now(timezone.utc) + timedelta(seconds=5 * job.attempts)
    else:
        job.status = "failed"
        job.finished_at = datetime.now(timezone.utc)
        if job.type in {"ingest_document", "reindex_document"} and payload.get("document_id"):
            document = db.get(Document, payload["document_id"])
            if document:
                document.status = "failed"
                document.error = job.error
    db.commit()


def run_claimed_job(job_id: str) -> None:
    """Execute a job already marked 'processing' (attempts incremented)."""
    db = SessionLocal()
    try:
        job = db.get(ProcessingJob, job_id)
        if not job or job.status != "processing":
            return
        try:
            result = _dispatch(db, job)
            job = db.get(ProcessingJob, job_id)
            if job:
                job.status = "completed"
                job.progress = 100
                job.result_json = json.dumps(result)
                job.finished_at = datetime.now(timezone.utc)
                db.commit()
        except Exception as exc:  # noqa: BLE001
            logger.exception("Job %s failed", job_id)
            db.rollback()
            job = db.get(ProcessingJob, job_id)
            if job:
                _mark_failed(db, job, exc)
    finally:
        db.close()


def process_job_sync(job_id: str) -> None:
    """Claim and execute a job in the current process (sync mode/tests)."""
    db = SessionLocal()
    try:
        job = db.get(ProcessingJob, job_id)
        if not job or job.status not in {"queued", "retry"}:
            return
        job.status = "processing"
        job.attempts += 1
        job.started_at = datetime.now(timezone.utc)
        job.progress = 10
        job.error = None
        db.commit()
    finally:
        db.close()
    run_claimed_job(job_id)


def recover_stale_jobs() -> int:
    """Requeue jobs left in 'processing' after a crash/restart.

    A document is marked ``processing`` before its job does any work. If the
    process dies in that window the job is requeued here, but the document would
    still look like it is being processed, so ``process_document`` would skip it
    as a duplicate and the job would "succeed" without ever finishing the
    document. Reset those documents to ``pending`` so the retry actually runs.
    """
    db = SessionLocal()
    try:
        stale = db.scalars(
            select(ProcessingJob).where(ProcessingJob.status == "processing")
        ).all()
        for job in stale:
            job.status = "retry"
            job.scheduled_at = datetime.now(timezone.utc)
            if job.type in {"ingest_document", "reindex_document"}:
                try:
                    payload = json.loads(job.payload_json or "{}")
                except json.JSONDecodeError:
                    payload = {}
                document = db.get(Document, payload.get("document_id")) if payload else None
                if document and document.status == "processing" and document.processed_at is None:
                    document.status = "pending"
                    document.error = "Recovered after an interrupted processing job"
        db.commit()
        return len(stale)
    finally:
        db.close()


def get_job(db: Session, user_id: str, job_id: str) -> ProcessingJob | None:
    return db.scalar(
        select(ProcessingJob).where(
            ProcessingJob.id == job_id, ProcessingJob.user_id == user_id
        )
    )


def job_traceback(exc: Exception) -> str:
    return "".join(traceback.format_exception(exc))
