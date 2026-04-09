"""
Job ingestion and semantic matching routes.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.core.config import get_settings
from app.models import Job, User
from app.repositories.job_repository import JobRepository
from app.schemas.job import (
    JobFindMatchesItem,
    JobFindMatchesRequest,
    JobFindMatchesResponse,
    JobIngestRequest,
    JobIngestResponse,
    JobMatchItem,
    JobMatchRequest,
    JobMatchResponse,
    JobResponse,
    JobSearchResponse,
    JobSourceIngestionResponse,
)
from app.services.career_scraper import CareerScraperService
from app.services.job_ingestion_service import JobIngestionService
from app.services.job_matching_service import JobMatchingService
from app.workers.celery_app import celery_app
from app.workers.tasks.job_tasks import backfill_job_embeddings_task, run_ingestion_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/jobs", tags=["jobs"])
settings = get_settings()


def _score(value: float | int | None) -> float:
    numeric = float(value or 0.0)
    return max(0.0, min(1.0, numeric))


def _embedding_as_list(value) -> list[float] | None:
    if value is None:
        return None
    if isinstance(value, list):
        return [float(item) for item in value]
    try:
        return [float(item) for item in value]
    except Exception:  # noqa: BLE001
        return None


def _to_job_response(job: Job, similarity_score: float | None = None) -> JobResponse:
    source_name = job.source_name
    state = inspect(job)
    if "source" not in state.unloaded and getattr(job, "source", None) is not None:
        source_name = job.source.name
    return JobResponse(
        id=job.id,
        source_id=job.source_id,
        source_name=source_name,
        title=job.title,
        company=job.company,
        location=job.location,
        description=job.description,
        job_url=job.job_url,
        external_id=job.external_id,
        employment_type=job.employment_type,
        salary_range=job.salary_range,
        salary_min_inr=job.salary_min_inr,
        salary_max_inr=job.salary_max_inr,
        posted_at=job.posted_at,
        search_keyword=job.search_keyword,
        search_location=job.search_location,
        job_country=job.job_country,
        job_city=job.job_city,
        experience_min=job.experience_min,
        experience_max=job.experience_max,
        is_internship=job.is_internship,
        is_fresher_friendly=job.is_fresher_friendly,
        is_verified_job=job.is_verified_job,
        is_india_focused=job.is_india_focused,
        is_india_job=job.is_india_job,
        is_verified_company=job.is_verified_company,
        ats_platform=job.ats_platform,
        ats_supported=bool(job.ats_platform) if job.ats_platform else None,
        company_reputation_score=job.company_reputation_score,
        discovered_at=job.discovered_at,
        skill_match_score=job.skill_match_score,
        created_at=job.created_at,
        updated_at=job.updated_at,
        similarity_score=similarity_score,
        embedding=_embedding_as_list(job.embedding),
    )


@router.post(
    "/ingest",
    response_model=JobSourceIngestionResponse,
    status_code=status.HTTP_200_OK,
)
async def ingest_jobs_from_sources(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> JobSourceIngestionResponse:
    """Trigger ingestion from all configured external job sources."""
    try:
        result = await JobIngestionService.ingest_from_sources(session)
        return JobSourceIngestionResponse(**result)
    except Exception as exc:
        logger.exception("job_source_ingest_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to ingest jobs from sources",
        ) from exc


@router.post("/ingest/pipeline", status_code=status.HTTP_200_OK)
async def ingest_jobs_full_pipeline(
    max_career_urls: int = Query(default=500, ge=1, le=10000),
    chunk_size: int = Query(default=80, ge=10, le=500),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Run full ingestion pipeline synchronously: APIs + career pages + embeddings + cleanup."""
    try:
        api_ingestion = await JobIngestionService.ingest_from_sources(session)
        career_ingestion = await CareerScraperService.scrape_and_ingest_chunked(
            session,
            max_urls=max_career_urls,
            chunk_size=chunk_size,
        )
        embedding_backfill = await JobIngestionService.backfill_missing_embeddings(session)
        deactivated_old_jobs = await JobIngestionService.deactivate_old_jobs(
            session,
            days=settings.JOB_DEACTIVATE_DAYS,
        )
        return {
            "status": "completed",
            "api_ingestion": api_ingestion,
            "career_ingestion": career_ingestion,
            "embedding_backfill": embedding_backfill,
            "deactivated_old_jobs": deactivated_old_jobs,
        }
    except Exception as exc:
        logger.exception("job_full_pipeline_ingest_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to run full ingestion pipeline",
        ) from exc


@router.post("/ingest/queue", status_code=status.HTTP_202_ACCEPTED)
async def queue_ingestion_pipeline(
    current_user: User = Depends(get_current_user),
) -> dict:
    """Queue ingestion pipeline in Celery for high-volume runs."""
    try:
        task = run_ingestion_pipeline.delay()
        return {"status": "queued", "task_id": task.id}
    except Exception as exc:
        logger.exception("job_ingestion_pipeline_queue_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to queue ingestion pipeline",
        ) from exc


@router.get("/ingest/status/{task_id}", status_code=status.HTTP_200_OK)
async def get_ingestion_task_status(
    task_id: str,
    current_user: User = Depends(get_current_user),
) -> dict:
    """Get Celery task status for queued ingestion pipeline."""
    result = celery_app.AsyncResult(task_id)
    payload: dict = {
        "task_id": task_id,
        "state": result.state,
    }
    if result.ready():
        payload["result"] = result.result
    return payload


@router.post("/embeddings/backfill", status_code=status.HTTP_202_ACCEPTED)
async def queue_embeddings_backfill(
    limit: int = Query(default=300, ge=1, le=5000),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Queue missing-embedding backfill job."""
    try:
        task = backfill_job_embeddings_task.delay(limit=limit)
        return {"status": "queued", "task_id": task.id, "limit": limit}
    except Exception as exc:
        logger.exception("job_embedding_backfill_queue_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to queue embedding backfill",
        ) from exc


@router.post(
    "/ingest/manual",
    response_model=JobIngestResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_job_manual(
    payload: JobIngestRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> JobIngestResponse:
    """Manual one-off job ingest endpoint."""
    try:
        job, created = await JobIngestionService.ingest_job(session, payload)
        return JobIngestResponse(job=_to_job_response(job), created=created)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("job_ingest_manual_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to ingest job",
        ) from exc


@router.post(
    "/match",
    response_model=JobMatchResponse,
    status_code=status.HTTP_200_OK,
)
async def match_jobs(
    payload: JobMatchRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> JobMatchResponse:
    """Match jobs semantically against resume text."""
    try:
        logger.info(
            "job_match_requested user_id=%s limit=%s resume_chars=%s",
            current_user.id,
            payload.limit,
            len(payload.resume_text or ""),
        )
        matched_rows = await JobMatchingService.find_matches(
            session=session,
            resume_text=payload.resume_text,
            user=current_user,
            limit=payload.limit,
            internship_mode=payload.internship_mode,
        )
        matches = [
            JobMatchItem(
                job=JobResponse(
                    id=row["id"],
                    source_id=row["source_id"],
                    source_name=row.get("source_name"),
                    title=row["title"],
                    company=row["company"],
                    location=row["location"],
                    description=row["description"],
                    job_url=row["job_url"],
                    external_id=row.get("external_id"),
                    employment_type=row["employment_type"],
                    salary_range=row["salary_range"],
                    salary_min_inr=row.get("salary_min_inr"),
                    salary_max_inr=row.get("salary_max_inr"),
                    posted_at=row["posted_at"],
                    search_keyword=row["search_keyword"],
                    search_location=row["search_location"],
                    job_country=row.get("job_country"),
                    job_city=row.get("job_city"),
                    experience_min=row.get("experience_min"),
                    experience_max=row.get("experience_max"),
                    is_internship=bool(row.get("is_internship")),
                    is_fresher_friendly=bool(row.get("is_fresher_friendly")),
                    is_verified_job=bool(row.get("is_verified_job")),
                    is_india_focused=bool(row.get("is_india_focused")),
                    is_india_job=bool(row.get("is_india_job")),
                    is_verified_company=(
                        row.get("is_verified_company")
                        if row.get("is_verified_company") is not None
                        else row.get("is_verified_job")
                    ),
                    ats_platform=row.get("ats_platform"),
                    ats_supported=row.get("ats_supported"),
                    company_reputation_score=row.get("company_reputation_score"),
                    discovered_at=row["discovered_at"],
                    skill_match_score=row["skill_match_score"],
                    created_at=row["created_at"],
                    updated_at=row["updated_at"],
                    similarity_score=_score(row["similarity_score"]),
                    final_score=float(row.get("final_score") or 0.0),
                    embedding=_embedding_as_list(row.get("embedding")),
                ),
                similarity_score=_score(row["similarity_score"]),
            )
            for row in matched_rows
        ]
        return JobMatchResponse(matches=matches)
    except Exception as exc:
        logger.exception("job_match_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to match jobs",
        ) from exc


@router.post(
    "/find-matches",
    response_model=JobFindMatchesResponse,
    status_code=status.HTTP_200_OK,
)
async def find_matches(
    payload: JobFindMatchesRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> JobFindMatchesResponse:
    """
    AI Job Finder endpoint.
    Flow: text -> embedding -> pgvector cosine query -> top matches.
    """
    try:
        logger.info(
            "job_find_matches_requested user_id=%s limit=%s resume_chars=%s",
            current_user.id,
            payload.limit,
            len(payload.resume_text or ""),
        )
        matched_rows = await JobMatchingService.find_matches(
            session=session,
            resume_text=payload.resume_text,
            user=current_user,
            limit=payload.limit,
            internship_mode=payload.internship_mode,
        )
        jobs = [
            JobFindMatchesItem(
                id=row["id"],
                title=row["title"],
                company=row["company"],
                location=row.get("location"),
                apply_url=row.get("job_url"),
                job_city=row.get("job_city"),
                job_country=row.get("job_country"),
                salary_min_inr=row.get("salary_min_inr"),
                salary_max_inr=row.get("salary_max_inr"),
                experience_min=row.get("experience_min"),
                experience_max=row.get("experience_max"),
                is_internship=bool(row.get("is_internship")),
                is_fresher_friendly=bool(row.get("is_fresher_friendly")),
                is_verified_job=bool(row.get("is_verified_job")),
                is_india_job=bool(row.get("is_india_job")),
                is_verified_company=(
                    row.get("is_verified_company")
                    if row.get("is_verified_company") is not None
                    else row.get("is_verified_job")
                ),
                ats_platform=row.get("ats_platform"),
                ats_supported=row.get("ats_supported"),
                similarity_score=_score(row.get("similarity_score")),
                match_score=float(row.get("match_score") or 0.0),
                final_score=float(row.get("final_score") or 0.0),
                embedding=_embedding_as_list(row.get("embedding")),
            )
            for row in matched_rows
        ]
        return JobFindMatchesResponse(jobs=jobs)
    except ValueError as exc:
        logger.exception("job_find_matches_validation_error")
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("job_find_matches_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to find job matches",
        ) from exc


@router.get("/recent", response_model=list[JobResponse])
async def recent_jobs(
    limit: int = Query(default=20, ge=1, le=200),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> list[JobResponse]:
    """Return recent ingested jobs."""
    jobs = await JobRepository.get_recent_jobs(session, limit=limit)
    return [_to_job_response(job) for job in jobs]


@router.get("", response_model=list[JobResponse])
async def recent_jobs_alias(
    limit: int = Query(default=20, ge=1, le=200),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> list[JobResponse]:
    """Backward-compatible alias for recent jobs."""
    jobs = await JobRepository.get_recent_jobs(session, limit=limit)
    return [_to_job_response(job) for job in jobs]


@router.get("/search", response_model=JobSearchResponse)
async def search_jobs(
    q: str | None = Query(default=None, min_length=1, max_length=255),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=500),
    internship_mode: bool = Query(default=False),
    include_inactive: bool = Query(default=False),
    india_only: bool = Query(default=False),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> JobSearchResponse:
    """Paginated job browsing endpoint for dashboard list views."""
    jobs = await JobRepository.list_jobs(
        session,
        skip=skip,
        limit=limit,
        internship_mode=internship_mode,
        include_inactive=include_inactive,
        query=q,
        india_only=india_only,
    )
    total = await JobRepository.count_jobs(
        session,
        internship_mode=internship_mode,
        include_inactive=include_inactive,
        query=q,
        india_only=india_only,
    )
    return JobSearchResponse(
        total=total,
        skip=skip,
        limit=limit,
        items=[_to_job_response(job) for job in jobs],
    )


@router.get("/debug", status_code=status.HTTP_200_OK)
async def jobs_debug(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Debug counters for job and embedding coverage."""
    total_jobs = await JobRepository.count_all(session)
    jobs_with_embeddings = await JobRepository.count_with_embeddings(session)
    jobs_without_embeddings = int(total_jobs or 0) - int(jobs_with_embeddings or 0)
    return {
        "total_jobs": int(total_jobs or 0),
        "jobs_with_embeddings": int(jobs_with_embeddings or 0),
        "jobs_without_embeddings": int(jobs_without_embeddings),
    }


@router.post("", response_model=JobIngestResponse, status_code=status.HTTP_201_CREATED)
async def ingest_job_alias(
    payload: JobIngestRequest,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> JobIngestResponse:
    """Backward-compatible alias for ingestion."""
    try:
        job, created = await JobIngestionService.ingest_job(session, payload)
        return JobIngestResponse(job=_to_job_response(job), created=created)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> JobResponse:
    """Get job by ID."""
    job = await JobRepository.get_by_id(session, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )
    return _to_job_response(job)
