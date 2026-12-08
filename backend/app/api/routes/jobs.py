from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import ProcessingJob, User
from app.schemas.common import Page
from app.schemas.job import JobOut
from app.services.serializers import job_out

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=Page[JobOut])
def list_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Page[JobOut]:
    query = select(ProcessingJob).where(ProcessingJob.user_id == user.id)
    count_query = select(func.count()).select_from(ProcessingJob).where(
        ProcessingJob.user_id == user.id
    )
    if status_filter:
        query = query.where(ProcessingJob.status == status_filter)
        count_query = count_query.where(ProcessingJob.status == status_filter)
    total = db.scalar(count_query) or 0
    jobs = db.scalars(
        query.order_by(ProcessingJob.created_at.desc(), ProcessingJob.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return Page(items=[job_out(job) for job in jobs], total=total, limit=limit, offset=offset)


@router.get("/{job_id}", response_model=JobOut)
def get_job(
    job_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobOut:
    job = db.scalar(
        select(ProcessingJob).where(
            ProcessingJob.id == job_id, ProcessingJob.user_id == user.id
        )
    )
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job_out(job)
