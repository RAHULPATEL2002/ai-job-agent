"""
Admin routes for triggering and monitoring discovery pipelines.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_admin, get_db_session
from app.models import User
from app.schemas.job import JobIngestRequest
from app.services.job_ingestion_service import JobIngestionService
from app.workers.celery_app import celery_app
from app.workers.tasks.discovery_tasks import get_last_discovery_status, run_periodic_discovery

router = APIRouter(prefix="/admin/discovery", tags=["admin-discovery"])


class DiscoveryRunRequest(BaseModel):
    keyword: Optional[str] = Field(default=None, min_length=2, max_length=255)
    location: Optional[str] = Field(default=None, min_length=1, max_length=255)


class AdminIngestionRequest(BaseModel):
    max_career_urls: int = Field(default=500, ge=1, le=10000)


@router.post("/run", status_code=status.HTTP_202_ACCEPTED)
async def run_discovery(
    payload: DiscoveryRunRequest | None = None,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_admin),
) -> dict:
    """
    Queue a discovery run.
    If keyword and location are omitted, configured discovery queries are used.
    """
    keyword = payload.keyword.strip() if payload and payload.keyword else None
    location = payload.location.strip() if payload and payload.location else None

    if (keyword and not location) or (location and not keyword):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="keyword and location must be provided together",
        )

    task = run_periodic_discovery.delay(keyword=keyword, location=location)
    return {
        "status": "queued",
        "task_id": task.id,
        "keyword": keyword,
        "location": location,
    }


@router.get("/status", status_code=status.HTTP_200_OK)
async def discovery_status(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_admin),
) -> dict:
    """Get latest discovery run status snapshot."""
    payload = get_last_discovery_status()

    task_id = payload.get("task_id")
    if task_id:
        async_result = celery_app.AsyncResult(task_id)
        payload["celery_state"] = async_result.state

    return payload


@router.post("/jobs/add", status_code=status.HTTP_201_CREATED)
async def admin_add_job(
    payload: JobIngestRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_admin),
) -> dict:
    """Admin-only manual job insertion."""
    job, created = await JobIngestionService.ingest_job(session, payload, embed_on_ingest=True)
    return {
        "status": "completed",
        "created": created,
        "job_id": str(job.id),
        "job_url": job.job_url,
        "source_name": job.source_name,
    }


@router.post("/jobs/ingest-now", status_code=status.HTTP_200_OK)
async def admin_ingest_now(
    payload: AdminIngestionRequest | None = None,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_admin),
) -> dict:
    """Admin-only synchronous ingestion pipeline run."""
    max_urls = payload.max_career_urls if payload else 500
    api_ingestion = await JobIngestionService.ingest_from_sources(session)
    from app.services.career_scraper import CareerScraperService

    career_ingestion = await CareerScraperService.scrape_and_ingest(
        session,
        max_urls=max_urls,
    )
    embedding_backfill = await JobIngestionService.backfill_missing_embeddings(session)
    deactivated_old = await JobIngestionService.deactivate_old_jobs(session)
    return {
        "status": "completed",
        "api_ingestion": api_ingestion,
        "career_ingestion": career_ingestion,
        "embedding_backfill": embedding_backfill,
        "deactivated_old_jobs": deactivated_old,
    }
