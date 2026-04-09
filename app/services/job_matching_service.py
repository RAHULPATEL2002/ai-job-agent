"""
Resilient vector matching service with graceful fallback.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models import Application, Job, User
from app.services.embedding_service import generate_embedding

logger = get_logger(__name__)
settings = get_settings()


class JobMatchingService:
    """Semantic matching with fallback to relaxed recent jobs."""

    MIN_SEMANTIC_RESULTS = 5
    MIN_KEYWORD_RESULTS = 5
    _APPLIED_OR_ACTIVE_APPLICATION_STATUSES = (
        "queued",
        "processing",
        "submitted",
        "applied",
        "auto_applied",
    )

    @staticmethod
    async def _existing_application_job_ids(
        session: AsyncSession,
        user_id: UUID,
    ) -> set[UUID]:
        if not hasattr(session, "execute"):
            return set()
        try:
            rows = (
                await session.execute(
                    select(Application.job_id).where(
                        Application.user_id == user_id,
                        Application.status.in_(JobMatchingService._APPLIED_OR_ACTIVE_APPLICATION_STATUSES),
                    )
                )
            ).all()
            return {row[0] for row in rows if row and row[0] is not None}
        except Exception:  # noqa: BLE001
            logger.exception("existing_application_job_ids_lookup_failed")
            return set()

    @staticmethod
    def _normalize_embedding_dimension(vector: list[float]) -> list[float]:
        expected = settings.EMBEDDING_DIMENSION
        if len(vector) == expected:
            return vector
        if len(vector) > expected:
            logger.warning(
                "matching_embedding_dimension_truncated expected=%s actual=%s",
                expected,
                len(vector),
            )
            return vector[:expected]
        logger.warning(
            "matching_embedding_dimension_padded expected=%s actual=%s",
            expected,
            len(vector),
        )
        return vector + [0.0] * (expected - len(vector))

    @staticmethod
    def _vector_literal(vector: list[float]) -> str:
        return "[" + ",".join(f"{value:.10f}" for value in vector) + "]"

    @staticmethod
    def _to_embedding_list(value: Any) -> list[float] | None:
        if value is None:
            return None
        if isinstance(value, list):
            return [float(item) for item in value]
        try:
            return [float(item) for item in value]
        except Exception:  # noqa: BLE001
            return None

    @staticmethod
    def _row_to_payload(row: dict[str, Any]) -> dict[str, Any]:
        similarity = float(row.get("similarity_score") or 0.0)
        skill_score = float(row.get("skill_match_score") or 0.0)
        match_score = float(row.get("match_score") or similarity or skill_score)
        if match_score <= 0.0 and skill_score > 0.0:
            match_score = skill_score
        ats_platform = row.get("ats_platform")
        return {
            **row,
            "similarity_score": max(0.0, min(1.0, similarity)),
            "match_score": max(0.0, min(2.0, match_score)),
            "final_score": max(0.0, min(2.0, float(row.get("final_score") or match_score))),
            "ats_supported": bool(ats_platform) if ats_platform else None,
            "is_verified_company": (
                row.get("is_verified_company")
                if row.get("is_verified_company") is not None
                else row.get("is_verified_job")
            ),
            "embedding": JobMatchingService._to_embedding_list(row.get("embedding")),
        }

    @staticmethod
    def _keyword_query_text(resume_text: str) -> str:
        tokens = [
            token.strip().lower()
            for token in resume_text.split()
            if token and len(token.strip()) >= 2
        ]
        deduped: list[str] = []
        seen: set[str] = set()
        for token in tokens:
            if token in seen:
                continue
            seen.add(token)
            deduped.append(token)
            if len(deduped) >= 16:
                break
        return " ".join(deduped)

    @staticmethod
    def _rescore_results(
        *,
        resume_text: str,
        rows: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if not rows:
            return rows

        similarities = [float(item.get("similarity_score") or 0.0) for item in rows]
        min_sim = min(similarities)
        max_sim = max(similarities)
        span = max(max_sim - min_sim, 1e-9)
        query_tokens = {
            token
            for token in resume_text.lower().split()
            if token and len(token) >= 2
        }

        rescored: list[dict[str, Any]] = []
        total = len(rows)
        for idx, row in enumerate(rows):
            similarity = float(row.get("similarity_score") or 0.0)
            normalized_similarity = (similarity - min_sim) / span if span > 1e-9 else (1.0 - (idx / max(total, 1)))
            title = str(row.get("title") or "").lower()
            company = str(row.get("company") or "").lower()
            description = str(row.get("description") or "").lower()
            haystack = f"{title} {company} {description}"
            if query_tokens:
                overlap = sum(1 for token in query_tokens if token in haystack) / len(query_tokens)
            else:
                overlap = 0.0
            raw_score = 0.65 * normalized_similarity + 0.35 * overlap
            score = max(0.0, min(1.0, raw_score))
            rescored.append(
                {
                    **row,
                    "match_score": score,
                    "final_score": score,
                    "similarity_score": max(0.0, min(1.0, similarity)),
                }
            )
        return rescored

    @staticmethod
    def _job_to_payload(job: Job) -> dict[str, Any]:
        source_name = job.source_name
        if source_name is None and getattr(job, "source", None) is not None:
            source_name = job.source.name
        skill_score = float(job.skill_match_score or 0.0)
        match_score = skill_score if skill_score > 0.0 else 0.35
        ats_platform = job.ats_platform
        return {
            "id": job.id,
            "source_id": job.source_id,
            "source_name": source_name,
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "description": job.description,
            "job_url": job.job_url,
            "external_id": job.external_id,
            "employment_type": job.employment_type,
            "salary_range": job.salary_range,
            "salary_min_inr": job.salary_min_inr,
            "salary_max_inr": job.salary_max_inr,
            "posted_at": job.posted_at,
            "search_keyword": job.search_keyword,
            "search_location": job.search_location,
            "job_country": job.job_country,
            "job_city": job.job_city,
            "experience_min": job.experience_min,
            "experience_max": job.experience_max,
            "is_internship": job.is_internship,
            "is_fresher_friendly": job.is_fresher_friendly,
            "is_verified_job": job.is_verified_job,
            "is_india_focused": job.is_india_focused,
            "is_india_job": job.is_india_job,
            "is_verified_company": job.is_verified_company,
            "ats_platform": ats_platform,
            "ats_supported": bool(ats_platform) if ats_platform else None,
            "company_reputation_score": job.company_reputation_score,
            "discovered_at": job.discovered_at,
            "skill_match_score": job.skill_match_score,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "similarity_score": 0.0,
            "match_score": max(0.0, min(2.0, match_score)),
            "final_score": max(0.0, min(2.0, match_score)),
            "embedding": JobMatchingService._to_embedding_list(job.embedding),
        }

    @staticmethod
    async def _semantic_vector_search(
        session: AsyncSession,
        *,
        query_embedding: list[float],
        user_id: UUID | None = None,
        limit: int,
        internship_mode: bool,
        excluded_job_ids: set[UUID] | None = None,
    ) -> list[dict[str, Any]]:
        vector_literal = JobMatchingService._vector_literal(query_embedding)
        probe_count = max(10, min(100, int(limit) * 10))
        await session.execute(text(f"SET LOCAL ivfflat.probes = {probe_count}"))

        stmt = text(
            """
            SELECT
                j.*,
                1 - (j.embedding <=> CAST(:query_embedding AS vector)) AS similarity_score
            FROM jobs AS j
            WHERE j.is_active = TRUE
              AND (j.job_country = 'India' OR j.job_country IS NULL)
              AND j.embedding IS NOT NULL
              AND (:internship_mode = FALSE OR COALESCE(j.is_internship, FALSE) = TRUE)
              AND NOT EXISTS (
                  SELECT 1
                  FROM applications AS a
                  WHERE a.job_id = j.id
                    AND a.user_id = CAST(:user_id AS uuid)
                    AND a.status IN ('queued', 'processing', 'submitted', 'applied', 'auto_applied')
              )
            ORDER BY j.embedding <=> CAST(:query_embedding AS vector)
            LIMIT :limit
            """
        )
        rows = (
            await session.execute(
                stmt,
                {
                    "query_embedding": vector_literal,
                    "internship_mode": internship_mode,
                    "user_id": str(user_id) if user_id is not None else None,
                    "limit": max(1, min(200, limit)),
                },
            )
        ).mappings().all()
        results = [JobMatchingService._row_to_payload(dict(row)) for row in rows]
        if excluded_job_ids:
            return [row for row in results if row.get("id") not in excluded_job_ids]
        return results

    @staticmethod
    async def _fallback_recent_jobs(
        session: AsyncSession,
        *,
        user_id: UUID | None = None,
        limit: int,
        internship_mode: bool,
        excluded_job_ids: set[UUID] | None = None,
    ) -> list[dict[str, Any]]:
        async def _run_query(
            *,
            active_only: bool,
            india_or_null_only: bool,
            internship_only: bool,
        ) -> list[Job]:
            stmt = select(Job).options(selectinload(Job.source))
            if active_only:
                stmt = stmt.where(Job.is_active.is_(True))
            if india_or_null_only:
                stmt = stmt.where(or_(Job.job_country == "India", Job.job_country.is_(None)))
            if internship_only:
                stmt = stmt.where(Job.is_internship.is_(True))
            if user_id is not None:
                stmt = stmt.where(
                    Job.id.not_in(
                        select(Application.job_id).where(
                            Application.user_id == user_id,
                            Application.status.in_(
                                JobMatchingService._APPLIED_OR_ACTIVE_APPLICATION_STATUSES
                            ),
                        )
                    )
                )
            stmt = stmt.order_by(Job.created_at.desc()).limit(limit)
            return (await session.execute(stmt)).scalars().all()

        fallback_steps = [
            {"active_only": True, "india_or_null_only": True, "internship_only": internship_mode},
            {"active_only": True, "india_or_null_only": False, "internship_only": internship_mode},
            {"active_only": False, "india_or_null_only": True, "internship_only": internship_mode},
            {"active_only": False, "india_or_null_only": False, "internship_only": internship_mode},
        ]
        if internship_mode:
            fallback_steps.extend(
                [
                    {"active_only": True, "india_or_null_only": True, "internship_only": False},
                    {"active_only": True, "india_or_null_only": False, "internship_only": False},
                    {"active_only": False, "india_or_null_only": True, "internship_only": False},
                    {"active_only": False, "india_or_null_only": False, "internship_only": False},
                ]
            )

        jobs: list[Job] = []
        for idx, step in enumerate(fallback_steps, start=1):
            jobs = await _run_query(**step)
            if jobs:
                if idx > 1:
                    logger.info(
                        "Fallback query used step=%s active_only=%s india_or_null_only=%s internship_only=%s count=%s",
                        idx,
                        step["active_only"],
                        step["india_or_null_only"],
                        step["internship_only"],
                        len(jobs),
                    )
                break

        payload = [JobMatchingService._job_to_payload(job) for job in jobs]
        if excluded_job_ids:
            return [row for row in payload if row.get("id") not in excluded_job_ids]
        return payload

    @staticmethod
    async def _keyword_fallback_search(
        session: AsyncSession,
        *,
        resume_text: str,
        user_id: UUID | None = None,
        limit: int,
        internship_mode: bool,
        query_embedding: list[float] | None = None,
        excluded_job_ids: set[UUID] | None = None,
    ) -> list[dict[str, Any]]:
        keyword_query = JobMatchingService._keyword_query_text(resume_text)
        if not keyword_query:
            return []
        like_query = f"%{keyword_query.replace(' ', '%')}%"

        if query_embedding is not None:
            vector_literal = JobMatchingService._vector_literal(query_embedding)
            stmt = text(
                """
                SELECT
                    j.*,
                    ts_rank_cd(
                        to_tsvector(
                            'simple',
                            coalesce(j.title, '') || ' ' ||
                            coalesce(j.company, '') || ' ' ||
                            coalesce(j.description, '')
                        ),
                        plainto_tsquery('simple', :keyword_query)
                    ) AS keyword_rank,
                    CASE
                        WHEN j.embedding IS NOT NULL
                        THEN GREATEST(
                            LEAST(
                                1 - (j.embedding <=> CAST(:query_embedding AS vector)),
                                1.0
                            ),
                            LEAST(
                                ts_rank_cd(
                                    to_tsvector(
                                        'simple',
                                        coalesce(j.title, '') || ' ' ||
                                        coalesce(j.company, '') || ' ' ||
                                        coalesce(j.description, '')
                                    ),
                                    plainto_tsquery('simple', :keyword_query)
                                ),
                                1.0
                            )
                        )
                        ELSE 0
                    END AS similarity_score
                FROM jobs AS j
                WHERE (j.is_active = TRUE OR j.is_active IS NULL)
                  AND (j.job_country = 'India' OR j.job_country IS NULL)
                  AND (:internship_mode = FALSE OR COALESCE(j.is_internship, FALSE) = TRUE)
                  AND NOT EXISTS (
                      SELECT 1
                      FROM applications AS a
                      WHERE a.job_id = j.id
                        AND a.user_id = CAST(:user_id AS uuid)
                        AND a.status IN ('queued', 'processing', 'submitted', 'applied', 'auto_applied')
                  )
                  AND (
                    to_tsvector(
                        'simple',
                        coalesce(j.title, '') || ' ' ||
                        coalesce(j.company, '') || ' ' ||
                        coalesce(j.description, '')
                    ) @@ plainto_tsquery('simple', :keyword_query)
                    OR lower(coalesce(j.title, '')) LIKE :like_query
                    OR lower(coalesce(j.description, '')) LIKE :like_query
                  )
                ORDER BY keyword_rank DESC, j.created_at DESC
                LIMIT :limit
                """
            )
            params: dict[str, Any] = {
                "keyword_query": keyword_query,
                "query_embedding": vector_literal,
                "internship_mode": internship_mode,
                "user_id": str(user_id) if user_id is not None else None,
                "like_query": like_query,
                "limit": max(1, min(200, limit)),
            }
        else:
            stmt = text(
                """
                SELECT
                    j.*,
                    ts_rank_cd(
                        to_tsvector(
                            'simple',
                            coalesce(j.title, '') || ' ' ||
                            coalesce(j.company, '') || ' ' ||
                            coalesce(j.description, '')
                        ),
                        plainto_tsquery('simple', :keyword_query)
                    ) AS keyword_rank,
                    LEAST(
                        ts_rank_cd(
                            to_tsvector(
                                'simple',
                                coalesce(j.title, '') || ' ' ||
                                coalesce(j.company, '') || ' ' ||
                                coalesce(j.description, '')
                            ),
                            plainto_tsquery('simple', :keyword_query)
                        ),
                        1.0
                    ) AS similarity_score
                FROM jobs AS j
                WHERE (j.is_active = TRUE OR j.is_active IS NULL)
                  AND (j.job_country = 'India' OR j.job_country IS NULL)
                  AND (:internship_mode = FALSE OR COALESCE(j.is_internship, FALSE) = TRUE)
                  AND NOT EXISTS (
                      SELECT 1
                      FROM applications AS a
                      WHERE a.job_id = j.id
                        AND a.user_id = CAST(:user_id AS uuid)
                        AND a.status IN ('queued', 'processing', 'submitted', 'applied', 'auto_applied')
                  )
                  AND (
                    to_tsvector(
                        'simple',
                        coalesce(j.title, '') || ' ' ||
                        coalesce(j.company, '') || ' ' ||
                        coalesce(j.description, '')
                    ) @@ plainto_tsquery('simple', :keyword_query)
                    OR lower(coalesce(j.title, '')) LIKE :like_query
                    OR lower(coalesce(j.description, '')) LIKE :like_query
                  )
                ORDER BY keyword_rank DESC, j.created_at DESC
                LIMIT :limit
                """
            )
            params = {
                "keyword_query": keyword_query,
                "internship_mode": internship_mode,
                "user_id": str(user_id) if user_id is not None else None,
                "like_query": like_query,
                "limit": max(1, min(200, limit)),
            }

        rows = (await session.execute(stmt, params)).mappings().all()
        results = [JobMatchingService._row_to_payload(dict(row)) for row in rows]
        if excluded_job_ids:
            return [row for row in results if row.get("id") not in excluded_job_ids]
        return results

    @staticmethod
    async def find_matches(
        session: AsyncSession,
        *,
        resume_text: str,
        user: User,
        limit: int = 10,
        internship_mode: bool = False,
    ) -> list[dict[str, Any]]:
        semantic_results: list[dict[str, Any]] = []
        query_embedding: list[float] | None = None
        excluded_job_ids = await JobMatchingService._existing_application_job_ids(session, user.id)
        if (settings.OPENAI_API_KEY or "").strip():
            try:
                query_embedding = await generate_embedding(resume_text)
                query_embedding = JobMatchingService._normalize_embedding_dimension(query_embedding)
                try:
                    semantic_results = await JobMatchingService._semantic_vector_search(
                        session,
                        query_embedding=query_embedding,
                        user_id=user.id,
                        limit=limit,
                        internship_mode=internship_mode,
                        excluded_job_ids=excluded_job_ids,
                    )
                except TypeError:
                    # Backward compatibility for monkeypatched/legacy signatures in tests.
                    semantic_results = await JobMatchingService._semantic_vector_search(
                        session,
                        query_embedding=query_embedding,
                        limit=limit,
                        internship_mode=internship_mode,
                    )
                logger.info("Found %s jobs with vector search", len(semantic_results))
            except Exception:  # noqa: BLE001
                logger.exception("vector_search_failed_falling_back_to_recent_jobs")
        else:
            logger.info("openai_key_missing_skipping_vector_search_using_keyword_fallback")

        if len(semantic_results) >= JobMatchingService.MIN_SEMANTIC_RESULTS:
            return JobMatchingService._rescore_results(
                resume_text=resume_text,
                rows=semantic_results[:limit],
            )

        try:
            try:
                keyword_results = await JobMatchingService._keyword_fallback_search(
                    session,
                    resume_text=resume_text,
                    user_id=user.id,
                    limit=limit,
                    internship_mode=internship_mode,
                    query_embedding=query_embedding,
                    excluded_job_ids=excluded_job_ids,
                )
            except TypeError:
                keyword_results = await JobMatchingService._keyword_fallback_search(
                    session,
                    resume_text=resume_text,
                    limit=limit,
                    internship_mode=internship_mode,
                    query_embedding=query_embedding,
                )
        except Exception:  # noqa: BLE001
            logger.exception("keyword_fallback_failed_using_recent_fallback")
            keyword_results = []
        if len(keyword_results) >= min(limit, JobMatchingService.MIN_KEYWORD_RESULTS):
            logger.info(
                "Keyword fallback used semantic=%s keyword=%s",
                len(semantic_results),
                len(keyword_results),
            )
            return JobMatchingService._rescore_results(
                resume_text=resume_text,
                rows=keyword_results[:limit],
            )

        try:
            fallback_results = await JobMatchingService._fallback_recent_jobs(
                session,
                user_id=user.id,
                limit=limit,
                internship_mode=internship_mode,
                excluded_job_ids=excluded_job_ids,
            )
        except TypeError:
            fallback_results = await JobMatchingService._fallback_recent_jobs(
                session,
                limit=limit,
                internship_mode=internship_mode,
            )
        logger.info("Fallback query used semantic=%s fallback=%s", len(semantic_results), len(fallback_results))

        if keyword_results and fallback_results:
            combined: list[dict[str, Any]] = []
            seen_ids: set[Any] = set()
            for row in keyword_results + fallback_results:
                row_id = row.get("id")
                if row_id in seen_ids:
                    continue
                seen_ids.add(row_id)
                combined.append(row)
                if len(combined) >= limit:
                    break
            if combined:
                return JobMatchingService._rescore_results(
                    resume_text=resume_text,
                    rows=combined[:limit],
                )

        if fallback_results:
            return JobMatchingService._rescore_results(
                resume_text=resume_text,
                rows=fallback_results[:limit],
            )

        if semantic_results:
            return JobMatchingService._rescore_results(
                resume_text=resume_text,
                rows=semantic_results[:limit],
            )

        total_jobs = int(
            (
                await session.execute(
                    select(func.count()).select_from(Job).where(Job.is_active.is_(True))
                )
            ).scalar_one()
            or 0
        )
        logger.info("Matching returned empty active_job_count=%s", total_jobs)
        return []

    @staticmethod
    async def get_job_by_id(session: AsyncSession, job_id: UUID) -> Job | None:
        query = select(Job).options(selectinload(Job.source)).where(Job.id == job_id)
        return (await session.execute(query)).scalar_one_or_none()
