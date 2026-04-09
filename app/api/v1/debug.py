"""
Debug routes for worker/task diagnostics.
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select

from app.api.dependencies import get_current_user
from app.api.dependencies import get_db_session
from app.models import Job, JobSource, User
from app.workers.tasks.core_tasks import debug_test_task
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/debug", tags=["debug"])


class DebugTaskRequest(BaseModel):
    message: str = Field(default="test-task", min_length=1, max_length=255)


@router.post("/run-test-task", status_code=status.HTTP_202_ACCEPTED)
async def run_test_task(
    payload: DebugTaskRequest | None = None,
    current_user: User = Depends(get_current_user),
) -> dict:
    """Queue a simple Celery test task and return task metadata."""
    try:
        message = payload.message if payload else "test-task"
        task = debug_test_task.delay(message=message)
        return {
            "status": "queued",
            "task_id": task.id,
            "message": message,
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to queue test task: {exc}",
        ) from exc


@router.get("/job_counts", status_code=status.HTTP_200_OK)
async def job_counts(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    total_jobs = int((await session.execute(select(func.count()).select_from(Job))).scalar_one() or 0)
    active_jobs = int(
        (
            await session.execute(
                select(func.count()).select_from(Job).where(Job.is_active.is_(True))
            )
        ).scalar_one()
        or 0
    )
    india_jobs = int(
        (
            await session.execute(
                select(func.count()).select_from(Job).where(Job.job_country == "India")
            )
        ).scalar_one()
        or 0
    )
    active_india_jobs = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Job)
                .where(Job.is_active.is_(True), Job.job_country == "India")
            )
        ).scalar_one()
        or 0
    )
    verified_jobs = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Job)
                .where(or_(Job.is_verified_company.is_(True), Job.is_verified_job.is_(True)))
            )
        ).scalar_one()
        or 0
    )
    active_verified_jobs = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Job)
                .where(
                    Job.is_active.is_(True),
                    or_(Job.is_verified_company.is_(True), Job.is_verified_job.is_(True)),
                )
            )
        ).scalar_one()
        or 0
    )
    ats_supported_jobs = int(
        (
            await session.execute(
                select(func.count()).select_from(Job).where(Job.ats_platform.is_not(None))
            )
        ).scalar_one()
        or 0
    )
    active_ats_supported_jobs = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Job)
                .where(Job.is_active.is_(True), Job.ats_platform.is_not(None))
            )
        ).scalar_one()
        or 0
    )
    jobs_with_embedding = int(
        (
            await session.execute(
                select(func.count()).select_from(Job).where(Job.embedding.is_not(None))
            )
        ).scalar_one()
        or 0
    )
    active_jobs_with_embedding = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Job)
                .where(Job.is_active.is_(True), Job.embedding.is_not(None))
            )
        ).scalar_one()
        or 0
    )
    return {
        "total_jobs": total_jobs,
        "active_jobs": active_jobs,
        "india_jobs": india_jobs,
        "active_india_jobs": active_india_jobs,
        "verified_jobs": verified_jobs,
        "active_verified_jobs": active_verified_jobs,
        "ats_supported_jobs": ats_supported_jobs,
        "active_ats_supported_jobs": active_ats_supported_jobs,
        "jobs_with_embedding": jobs_with_embedding,
        "active_jobs_with_embedding": active_jobs_with_embedding,
    }


@router.get("/ingestion_status", status_code=status.HTTP_200_OK)
async def ingestion_status(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    total_jobs = int((await session.execute(select(func.count()).select_from(Job))).scalar_one() or 0)
    jobs_last_24h = int(
        (
            await session.execute(
                select(func.count()).select_from(Job).where(Job.created_at >= since)
            )
        ).scalar_one()
        or 0
    )
    sources_active = int(
        (
            await session.execute(
                select(func.count()).select_from(JobSource).where(JobSource.is_active.is_(True))
            )
        ).scalar_one()
        or 0
    )
    if sources_active == 0:
        sources_active = int(
            (
                await session.execute(
                    select(func.count(func.distinct(Job.source_name))).select_from(Job)
                )
            ).scalar_one()
            or 0
        )
    india_jobs = int(
        (
            await session.execute(
                select(func.count())
                .select_from(Job)
                .where(
                    or_(
                        Job.job_country == "India",
                        Job.is_india_job.is_(True),
                        Job.is_india_focused.is_(True),
                    )
                )
            )
        ).scalar_one()
        or 0
    )
    active_jobs = int(
        (
            await session.execute(
                select(func.count()).select_from(Job).where(Job.is_active.is_(True))
            )
        ).scalar_one()
        or 0
    )
    jobs_with_embeddings = int(
        (
            await session.execute(
                select(func.count()).select_from(Job).where(Job.embedding.is_not(None))
            )
        ).scalar_one()
        or 0
    )
    source_rows = (
        await session.execute(
            select(
                Job.source_name,
                func.count().label("count"),
            )
            .where(Job.is_active.is_(True))
            .group_by(Job.source_name)
            .order_by(func.count().desc())
            .limit(20)
        )
    ).all()
    top_sources = {
        (row[0] or "unknown"): int(row[1] or 0)
        for row in source_rows
    }
    return {
        "total_jobs": total_jobs,
        "active_jobs": active_jobs,
        "jobs_last_24h": jobs_last_24h,
        "sources_active": sources_active,
        "india_jobs": india_jobs,
        "jobs_with_embeddings": jobs_with_embeddings,
        "jobs_without_embeddings": max(0, total_jobs - jobs_with_embeddings),
        "top_sources": top_sources,
    }
