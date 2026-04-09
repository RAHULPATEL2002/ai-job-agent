"""
Job search and matching agent: Find and rank jobs efficiently.
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.services.job_matching_service import JobMatchingService
from app.services.resume_matching_service import ResumeMatchingService

logger = logging.getLogger(__name__)


class JobSearchAgent:
    """Autonomous agent for job search and filtering."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def search_and_rank(
        self,
        user_id: UUID,
        resume_embedding: list[float] | None,
        filters: dict[str, Any],
    ) -> list[dict]:
        """Search and rank jobs for user using semantic or fallback matching."""
        try:
            logger.info("job_search_agent_started user_id=%s", user_id)
            limit = max(1, min(100, int(filters.get("limit", 25))))
            internship_mode = bool(filters.get("internship_mode", False))
            resume_text = str(filters.get("resume_text") or "").strip()

            if resume_embedding:
                matched_jobs = await ResumeMatchingService.match_jobs_for_resume(
                    self.session,
                    resume_embedding=resume_embedding,
                    user_id=user_id,
                    limit=limit,
                )
                if internship_mode:
                    matched_jobs = [row for row in matched_jobs if bool(row.get("is_internship"))]
                logger.info("job_search_agent_completed user_id=%s matches=%s", user_id, len(matched_jobs))
                return matched_jobs

            user = (
                await self.session.execute(select(User).where(User.id == user_id))
            ).scalars().first()
            if user is None:
                raise ValueError("User not found for job search agent")
            matched_rows = await JobMatchingService.find_matches(
                session=self.session,
                resume_text=resume_text or "software engineer",
                user=user,
                limit=limit,
                internship_mode=internship_mode,
            )
            normalized = [
                {
                    "job_id": row.get("id"),
                    "title": row.get("title"),
                    "company": row.get("company"),
                    "location": row.get("location"),
                    "job_url": row.get("job_url"),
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
                    "similarity_score": float(row.get("similarity_score") or 0.0),
                    "match_score": float(row.get("match_score") or 0.0),
                    "final_score": float(row.get("final_score") or 0.0),
                }
                for row in matched_rows
            ]
            logger.info("job_search_agent_completed user_id=%s matches=%s", user_id, len(normalized))
            return normalized

        except Exception as e:
            logger.error("job_search_agent_error user_id=%s error=%s", user_id, e)
            raise
