"""
Job ingestion and career scraping Celery tasks.
"""

from __future__ import annotations

import asyncio
import logging

from app.core.config import get_settings
from app.core.database import db, init_db
from app.services.career_scraper import CareerScraperService
from app.services.job_ingestion_service import JobIngestionService
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)
settings = get_settings()


async def _ingest_jobs_async() -> dict:
    if db.session_maker is None:
        await init_db()

    async for session in db.get_session():
        result = await JobIngestionService.ingest_from_sources(session)
        logger.info("job_ingestion_task_completed result=%s", result)
        return result
    return {"status": "failed", "detail": "Unable to open database session"}


async def _run_ingestion_pipeline_async() -> dict:
    if db.session_maker is None:
        await init_db()

    async for session in db.get_session():
        api_ingestion = await JobIngestionService.ingest_from_sources(session)
        career_ingestion = await CareerScraperService.scrape_and_ingest_chunked(
            session,
            max_urls=settings.CAREER_SCRAPER_MAX_URLS_PER_RUN,
            chunk_size=80,
        )
        embedding_backfill = await JobIngestionService.backfill_missing_embeddings(session)
        deactivated = await JobIngestionService.deactivate_old_jobs(
            session,
            days=settings.JOB_DEACTIVATE_DAYS,
        )
        summary = {
            "status": "completed",
            "api_ingestion": api_ingestion,
            "career_ingestion": career_ingestion,
            "embedding_backfill": embedding_backfill,
            "deactivated_old_jobs": deactivated,
        }
        logger.info("job_ingestion_pipeline_completed summary=%s", summary)
        return summary
    return {"status": "failed", "detail": "Unable to open database session"}


async def _backfill_embeddings_async(limit: int | None = None) -> dict:
    if db.session_maker is None:
        await init_db()

    async for session in db.get_session():
        result = await JobIngestionService.backfill_missing_embeddings(
            session,
            limit=limit,
        )
        logger.info("job_embedding_backfill_task_completed result=%s", result)
        return result
    return {"processed": 0, "updated": 0, "failed": 0}


@celery_app.task(name="app.workers.tasks.ingest_jobs_task")
def ingest_jobs_task():
    """Fetch jobs from external APIs and ingest them."""
    logger.info("ingest_jobs_task_started")
    return asyncio.run(_ingest_jobs_async())


@celery_app.task(name="app.workers.tasks.run_ingestion_pipeline")
def run_ingestion_pipeline():
    """
    Full ingestion pipeline:
    1) external API ingestion
    2) ATS career page scraping + ingest
    3) stale-job deactivation (45 days)
    """
    logger.info("run_ingestion_pipeline_started")
    return asyncio.run(_run_ingestion_pipeline_async())


@celery_app.task(name="app.workers.tasks.backfill_job_embeddings_task")
def backfill_job_embeddings_task(limit: int | None = None):
    """Backfill embeddings for jobs that were ingested without vectors."""
    logger.info("backfill_job_embeddings_task_started limit=%s", limit)
    return asyncio.run(_backfill_embeddings_async(limit=limit))


@celery_app.task(name="app.workers.tasks.job_tasks.fetch_and_ingest_jobs")
def fetch_and_ingest_jobs():
    """Backward-compatible alias for full ingestion pipeline."""
    return run_ingestion_pipeline()


@celery_app.task(name="app.workers.tasks.scrape_jobs")
def scrape_jobs():
    """Backward-compatible alias for full ingestion pipeline."""
    return run_ingestion_pipeline()
