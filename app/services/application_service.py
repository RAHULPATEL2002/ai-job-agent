"""
Application service: Track job applications.
"""

import logging
from uuid import UUID
from typing import List, Optional
from datetime import datetime, timezone

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Application, Job, Resume
from app.schemas.application import ApplicationCreate, ApplicationStatusUpdate
from app.services.ai_matching_engine import AIMatchingEngine

logger = logging.getLogger(__name__)


class ApplicationService:
    """Handle application tracking."""

    @staticmethod
    async def _get_application_model(
        session: AsyncSession,
        application_id: UUID,
        user_id: UUID,
    ) -> Optional[Application]:
        query = select(Application).where(
            and_(
                Application.id == application_id,
                Application.user_id == user_id,
            )
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def apply_to_job(
        session: AsyncSession,
        user_id: UUID,
        apply_data: ApplicationCreate,
    ) -> Optional[Application]:
        """Create application record."""
        try:
            # Check if already applied
            existing_query = select(Application).where(
                and_(
                    Application.user_id == user_id,
                    Application.job_id == apply_data.job_id,
                )
            )
            result = await session.execute(existing_query)
            if result.scalar_one_or_none():
                logger.warning(f"User {user_id} already applied to job {apply_data.job_id}")
                return None

            # Get resume and job for match score
            resume_query = select(Resume).where(
                Resume.id == apply_data.resume_id,
                Resume.user_id == user_id,
            )
            result = await session.execute(resume_query)
            resume = result.scalar_one_or_none()

            job_query = select(Job).where(Job.id == apply_data.job_id)
            result = await session.execute(job_query)
            job = result.scalar_one_or_none()

            if not resume or not job:
                logger.error("Resume or job not found")
                return None

            match_score = 0.0
            skill_match_score = 0.0
            embedding_similarity = 0.0
            experience_score = 0.0
            location_score = 0.0
            final_match_score = 0.0
            try:
                matching_engine = AIMatchingEngine()
                breakdown = await matching_engine.score_resume_job(
                    resume_text=resume.raw_text,
                    job_description=job.description,
                    resume_embedding=resume.resume_embedding,
                    job_embedding=job.embedding,
                    resume_experience_years=resume.experience_years,
                    job_location=job.location,
                )
                skill_match_score = breakdown.skill_match_score
                embedding_similarity = breakdown.embedding_similarity
                experience_score = breakdown.experience_score
                location_score = breakdown.location_score
                final_match_score = breakdown.final_match_score
                match_score = breakdown.final_match_score
            except Exception as exc:  # noqa: BLE001
                logger.warning("application_ai_matching_failed job_id=%s error=%s", job.id, exc)

            # Create application
            application = Application(
                user_id=user_id,
                job_id=apply_data.job_id,
                resume_id=apply_data.resume_id,
                match_score=max(0.0, min(1.0, match_score)),
                skill_match_score=skill_match_score,
                embedding_similarity=embedding_similarity,
                experience_score=experience_score,
                location_score=location_score,
                final_match_score=final_match_score,
                status="submitted",
                applied_at=datetime.now(timezone.utc),
                submitted_at=datetime.now(timezone.utc),
            )

            session.add(application)
            await session.commit()
            logger.info(f"Created application {application.id} (score={match_score:.2f})")
            return application

        except Exception as e:
            logger.error(f"Error applying to job: {e}")
            await session.rollback()
            return None

    @staticmethod
    async def get_application(
        session: AsyncSession,
        application_id: UUID,
        user_id: UUID,
    ) -> Optional[dict]:
        """Get application (with user ownership check)."""
        query = (
            select(
                Application.id,
                Application.user_id,
                Application.job_id,
                Application.resume_id,
                Application.match_score,
                Application.skill_match_score,
                Application.embedding_similarity,
                Application.experience_score,
                Application.location_score,
                Application.final_match_score,
                Application.status,
                Application.applied_at,
                Application.submitted_at,
                Application.confirmation_screenshot_path,
                Application.error_message,
                Application.ats_platform,
                Application.auto_applied_at,
                Application.tailored_summary,
                Application.cover_letter,
                Application.notes,
                Application.created_at,
                Application.updated_at,
                Job.title.label("job_title"),
                Job.company.label("company_name"),
                Job.location.label("job_location"),
                Job.salary_min_inr.label("salary_min_inr"),
                Job.salary_max_inr.label("salary_max_inr"),
                func.coalesce(Job.is_verified_company, Job.is_verified_job, False).label(
                    "is_verified_company"
                ),
                func.coalesce(Job.is_india_job, Job.is_india_focused, False).label("is_india_job"),
                func.coalesce(Application.ats_platform, Job.ats_platform).label("resolved_ats_platform"),
            )
            .join(Job, Job.id == Application.job_id)
            .where(
                and_(
                    Application.id == application_id,
                    Application.user_id == user_id,
                )
            )
        )
        result = await session.execute(query)
        row = result.one_or_none()
        if row is None:
            return None
        data = row._mapping
        payload = dict(data)
        if not payload.get("ats_platform") and payload.get("resolved_ats_platform"):
            payload["ats_platform"] = payload["resolved_ats_platform"]
        return payload

    @staticmethod
    async def get_user_applications(
        session: AsyncSession,
        user_id: UUID,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 50,
    ) -> List[dict]:
        """Get user's applications."""
        query = (
            select(
                Application.id,
                Application.job_id,
                Application.status,
                Application.match_score,
                Application.final_match_score,
                Application.applied_at,
                Application.submitted_at,
                Application.confirmation_screenshot_path,
                Application.error_message,
                func.coalesce(Application.ats_platform, Job.ats_platform).label("ats_platform"),
                Application.auto_applied_at,
                Application.created_at,
                Job.title.label("job_title"),
                Job.company.label("company_name"),
                Job.location.label("job_location"),
                Job.salary_min_inr.label("salary_min_inr"),
                Job.salary_max_inr.label("salary_max_inr"),
                func.coalesce(Job.is_verified_company, Job.is_verified_job, False).label(
                    "is_verified_company"
                ),
                func.coalesce(Job.is_india_job, Job.is_india_focused, False).label("is_india_job"),
            )
            .join(Job, Job.id == Application.job_id)
            .where(Application.user_id == user_id)
            .order_by(Application.applied_at.desc())
            .offset(skip)
            .limit(limit)
        )

        if status:
            query = query.where(Application.status == status)

        result = await session.execute(query)
        rows = result.all()
        return [
            {
                "id": row.id,
                "job_id": row.job_id,
                "job_title": row.job_title,
                "company_name": row.company_name,
                "job_location": row.job_location,
                "salary_min_inr": row.salary_min_inr,
                "salary_max_inr": row.salary_max_inr,
                "is_verified_company": bool(row.is_verified_company),
                "is_india_job": bool(row.is_india_job),
                "status": row.status,
                "match_score": row.match_score,
                "final_match_score": row.final_match_score,
                "applied_at": row.applied_at,
                "submitted_at": row.submitted_at,
                "confirmation_screenshot_path": row.confirmation_screenshot_path,
                "error_message": row.error_message,
                "ats_platform": row.ats_platform,
                "auto_applied_at": row.auto_applied_at,
                "created_at": row.created_at,
            }
            for row in rows
        ]

    @staticmethod
    async def update_application_status(
        session: AsyncSession,
        application_id: UUID,
        user_id: UUID,
        update_data: ApplicationStatusUpdate,
    ) -> Optional[Application]:
        """Update application status."""
        application = await ApplicationService._get_application_model(
            session,
            application_id,
            user_id,
        )
        if not application:
            return None

        application.status = update_data.status
        if update_data.notes:
            application.notes = update_data.notes

        application.updated_at = datetime.utcnow()
        await session.commit()
        logger.info(f"Updated application {application_id} status to {update_data.status}")
        return application

    @staticmethod
    async def get_application_stats(
        session: AsyncSession,
        user_id: UUID,
    ) -> dict:
        """Get application statistics for user."""
        query = select(Application).where(Application.user_id == user_id)
        result = await session.execute(query)
        applications = result.scalars().all()

        if not applications:
            return {
                "total": 0,
                "applied": 0,
                "queued": 0,
                "processing": 0,
                "submitted": 0,
                "failed": 0,
                "auto_applied": 0,
                "viewed": 0,
                "interview": 0,
                "rejected": 0,
                "offer": 0,
                "accepted": 0,
                "avg_match_score": 0.0,
            }

        status_counts = {}
        for app in applications:
            status_counts[app.status] = status_counts.get(app.status, 0) + 1

        return {
            "total": len(applications),
            "applied": status_counts.get("applied", 0),
            "queued": status_counts.get("queued", 0),
            "processing": status_counts.get("processing", 0),
            "submitted": status_counts.get("submitted", 0),
            "failed": status_counts.get("failed", 0),
            "auto_applied": status_counts.get("auto_applied", 0),
            "viewed": status_counts.get("viewed", 0),
            "interview": status_counts.get("interview", 0),
            "rejected": status_counts.get("rejected", 0),
            "offer": status_counts.get("offer", 0),
            "accepted": status_counts.get("accepted", 0),
            "avg_match_score": sum(
                (a.final_match_score if a.final_match_score is not None else a.match_score)
                for a in applications
            )
            / len(applications),
        }

    @staticmethod
    async def delete_application(
        session: AsyncSession,
        application_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Delete application."""
        application = await ApplicationService._get_application_model(
            session,
            application_id,
            user_id,
        )
        if not application:
            return False

        await session.delete(application)
        await session.commit()
        logger.info(f"Deleted application {application_id}")
        return True
