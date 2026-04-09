"""
Resume-centric semantic matching service.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
settings = get_settings()


class ResumeMatchingService:
    """Match jobs for a resume embedding using pgvector cosine distance."""

    @staticmethod
    def normalize_embedding_dimension(vector: list[float]) -> list[float]:
        expected = settings.EMBEDDING_DIMENSION
        if len(vector) == expected:
            return vector
        if len(vector) > expected:
            logger.warning(
                "resume_embedding_dimension_truncated expected=%s actual=%s",
                expected,
                len(vector),
            )
            return vector[:expected]
        logger.warning(
            "resume_embedding_dimension_padded expected=%s actual=%s",
            expected,
            len(vector),
        )
        return vector + [0.0] * (expected - len(vector))

    @staticmethod
    def _vector_literal(vector: list[float]) -> str:
        return "[" + ",".join(f"{item:.10f}" for item in vector) + "]"

    @staticmethod
    async def match_jobs_for_resume(
        session: AsyncSession,
        *,
        resume_embedding: list[float],
        user_id: UUID,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """
        Return top jobs ordered by cosine distance.
        """
        normalized = ResumeMatchingService.normalize_embedding_dimension(resume_embedding)
        vector_literal = ResumeMatchingService._vector_literal(normalized)

        query = text(
            """
            SELECT
                j.id AS job_id,
                j.title,
                j.company,
                j.location,
                j.job_url,
                j.job_city,
                j.job_country,
                j.salary_min_inr,
                j.salary_max_inr,
                j.experience_min,
                j.experience_max,
                j.is_internship,
                j.is_fresher_friendly,
                j.is_verified_job,
                COALESCE(j.is_verified_company, j.is_verified_job, FALSE) AS is_verified_company,
                COALESCE(j.is_india_job, j.is_india_focused, FALSE) AS is_india_job,
                j.ats_platform,
                1 - (j.embedding <=> CAST(:resume_embedding AS vector)) AS similarity_score,
                COALESCE(
                    j.skill_match_score,
                    1 - (j.embedding <=> CAST(:resume_embedding AS vector))
                ) AS match_score,
                COALESCE(
                    j.skill_match_score,
                    1 - (j.embedding <=> CAST(:resume_embedding AS vector))
                ) AS final_score
            FROM jobs AS j
            WHERE j.is_active = TRUE
              AND COALESCE(j.is_india_job, j.is_india_focused, FALSE) = TRUE
              AND j.embedding IS NOT NULL
            ORDER BY j.embedding <=> CAST(:resume_embedding AS vector)
            LIMIT :limit
            """
        )

        rows = (
            await session.execute(
                query,
                {
                    "resume_embedding": vector_literal,
                    "limit": max(1, min(100, limit)),
                },
            )
        ).mappings().all()

        results: list[dict[str, Any]] = []
        for row in rows:
            similarity = float(row["similarity_score"] or 0.0)
            match_score = float(row["match_score"] or similarity)
            results.append(
                {
                    "job_id": row["job_id"],
                    "title": row["title"],
                    "company": row["company"],
                    "location": row["location"],
                    "job_url": row["job_url"],
                    "job_city": row.get("job_city"),
                    "job_country": row.get("job_country"),
                    "salary_min_inr": row.get("salary_min_inr"),
                    "salary_max_inr": row.get("salary_max_inr"),
                    "experience_min": row.get("experience_min"),
                    "experience_max": row.get("experience_max"),
                    "is_internship": bool(row.get("is_internship")),
                    "is_fresher_friendly": bool(row.get("is_fresher_friendly")),
                    "is_verified_job": bool(row.get("is_verified_job")),
                    "is_verified_company": bool(row.get("is_verified_company")),
                    "is_india_job": bool(row.get("is_india_job")),
                    "ats_platform": row.get("ats_platform"),
                    "similarity_score": max(0.0, min(1.0, similarity)),
                    "match_score": max(0.0, min(2.0, match_score)),
                    "final_score": max(0.0, min(2.0, float(row.get("final_score") or match_score))),
                }
            )

        logger.info(
            "resume_matching_completed user_id=%s limit=%s matches=%s",
            user_id,
            limit,
            len(results),
        )
        return results
