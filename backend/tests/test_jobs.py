from __future__ import annotations

import json
import uuid

from sqlalchemy import select

from app.database.session import SessionLocal
from app.models import Document, ProcessingJob, User
from app.services.jobs import process_job_sync, recover_stale_jobs


def test_recover_stale_job_reprocesses_interrupted_document(client, auth):
    """A crash between "processing" and the final commit must not strand a doc."""
    db = SessionLocal()
    try:
        user_id = db.scalar(select(User.id).where(User.email == auth["X-Test-Email"]))
        document = Document(
            user_id=user_id,
            title="Interrupted import",
            source_type="paste",
            raw_text="recover me",
            cleaned_text="recover me",
            content_hash=uuid.uuid4().hex,
            status="processing",
        )
        db.add(document)
        db.flush()
        job = ProcessingJob(
            user_id=user_id,
            type="ingest_document",
            payload_json=json.dumps({"document_id": document.id}),
            status="processing",
            attempts=1,
        )
        db.add(job)
        db.commit()
        document_id, job_id = document.id, job.id
    finally:
        db.close()

    assert recover_stale_jobs() >= 1

    db = SessionLocal()
    try:
        recovered = db.get(Document, document_id)
        requeued = db.get(ProcessingJob, job_id)
        assert recovered is not None
        assert recovered.status == "pending"
        assert (recovered.error or "").startswith("Recovered")
        assert requeued is not None
        assert requeued.status == "retry"
    finally:
        db.close()

    # The retry must actually run. Before recovery reset the document, the
    # "already processing" guard skipped it and the job completed with the
    # document stuck in "processing" forever.
    process_job_sync(job_id)

    db = SessionLocal()
    try:
        finished = db.get(Document, document_id)
        job = db.get(ProcessingJob, job_id)
        assert finished is not None
        assert finished.status == "ready"
        assert job is not None
        assert job.status == "completed"
    finally:
        db.close()
