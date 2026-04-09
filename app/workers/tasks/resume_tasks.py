"""
Resume background tasks.
"""

from __future__ import annotations

import asyncio
import logging
from uuid import UUID

from app.core.database import db, init_db
from app.models import Resume
from app.services.resume_service import ResumeService
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


async def _generate_resume_embedding_async(resume_id: str, limit: int = 20) -> dict:
    if db.session_maker is None:
        await init_db()

    try:
        resume_uuid = UUID(str(resume_id))
    except ValueError as exc:
        return {
            "status": "failed",
            "resume_id": resume_id,
            "detail": f"Invalid resume id: {exc}",
            "matches": [],
        }

    async for session in db.get_session():
        resume = await session.get(Resume, resume_uuid)
        if resume is None:
            return {
                "status": "failed",
                "resume_id": str(resume_uuid),
                "detail": "Resume not found",
                "matches": [],
            }

        logger.info("generate_resume_embedding_task_started resume_id=%s", resume_id)
        resume.processing_status = "processing"
        resume.processing_error = None
        await session.commit()

        try:
            result = await ResumeService.complete_resume_embedding_and_match(
                session,
                resume_id=resume_uuid,
                limit=limit,
            )
            matches = result.get("matches", [])
            logger.info(
                "generate_resume_embedding_task_completed resume_id=%s matches=%s",
                resume_id,
                len(matches),
            )
            return {
                "status": "completed",
                "resume_id": str(resume_uuid),
                "matches": matches,
            }
        except Exception as exc:  # noqa: BLE001
            logger.exception("generate_resume_embedding_task_failed resume_id=%s", resume_id)
            return {
                "status": "failed",
                "resume_id": str(resume_uuid),
                "detail": str(exc),
                "matches": [],
            }

    return {
        "status": "failed",
        "resume_id": str(resume_uuid),
        "detail": "Session unavailable",
        "matches": [],
    }


@celery_app.task(name="app.workers.tasks.generate_resume_embedding_task")
def generate_resume_embedding_task(resume_id: str, limit: int = 20):
    """Generate resume embedding and semantic matches asynchronously."""
    return asyncio.run(_generate_resume_embedding_async(resume_id, limit=limit))
