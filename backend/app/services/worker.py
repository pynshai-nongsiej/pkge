from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from sqlalchemy import or_, select

from app.core.config import settings
from app.core.logging import get_logger
from app.database.session import SessionLocal
from app.models import ProcessingJob
from app.services.jobs import run_claimed_job

logger = get_logger(__name__)

_stop_event: asyncio.Event | None = None
_task: asyncio.Task | None = None


def _claim_jobs(limit: int) -> list[str]:
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        query = (
            select(ProcessingJob)
            .where(
                ProcessingJob.status.in_(["queued", "retry"]),
                or_(ProcessingJob.scheduled_at.is_(None), ProcessingJob.scheduled_at <= now),
            )
            .order_by(ProcessingJob.created_at)
            .limit(limit)
        )
        if not settings.is_sqlite:
            query = query.with_for_update(skip_locked=True)
        jobs = db.scalars(query).all()
        ids = [job.id for job in jobs]
        for job in jobs:
            job.status = "processing"
            job.attempts += 1
            job.started_at = now
        db.commit()
        return ids
    finally:
        db.close()


async def _loop() -> None:
    assert _stop_event is not None
    logger.info("Background worker started (concurrency=%d)", settings.background_concurrency)
    while not _stop_event.is_set():
        try:
            ids = await asyncio.to_thread(_claim_jobs, settings.background_concurrency)
            if ids:
                await asyncio.gather(
                    *(asyncio.to_thread(run_claimed_job, job_id) for job_id in ids),
                    return_exceptions=True,
                )
        except Exception:  # noqa: BLE001
            logger.exception("Worker loop error")
        try:
            await asyncio.wait_for(_stop_event.wait(), timeout=1.5)
        except asyncio.TimeoutError:
            pass
    logger.info("Background worker stopped")


def start_worker() -> None:
    global _stop_event, _task
    if settings.sync_processing or _task is not None:
        return
    _stop_event = asyncio.Event()
    _task = asyncio.create_task(_loop())


async def stop_worker() -> None:
    global _task, _stop_event
    if _stop_event:
        _stop_event.set()
    if _task:
        try:
            await asyncio.wait_for(_task, timeout=10)
        except asyncio.TimeoutError:
            _task.cancel()
    _task = None
    _stop_event = None
