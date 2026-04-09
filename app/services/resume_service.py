"""
Resume service: upload extraction, persistence, and matching orchestration.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Resume
from app.repositories.resume_repository import ResumeRepository
from app.schemas.resume import ResumeUpdate
from app.services.embedding_service import generate_embedding
from app.services.resume_matching_service import ResumeMatchingService
from app.utils.parser import extract_skills
from app.utils.resume_parser import extract_text_from_file

logger = logging.getLogger(__name__)


class ResumeService:
    """Handle resume lifecycle operations."""

    MIN_TEXT_LENGTH = 200
    EXTRACTION_TIMEOUT_SECONDS = 45

    @staticmethod
    async def extract_resume_text(file_name: str, file_bytes: bytes) -> str:
        """Extract and validate resume text from PDF/DOCX bytes."""
        try:
            text = await asyncio.wait_for(
                asyncio.to_thread(extract_text_from_file, file_name, file_bytes),
                timeout=ResumeService.EXTRACTION_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            raise ValueError("File parsing timed out. Please try another file.") from exc

        cleaned = " ".join(text.split()).strip()
        if len(cleaned) < ResumeService.MIN_TEXT_LENGTH:
            raise ValueError(
                f"Resume text is too short. Minimum {ResumeService.MIN_TEXT_LENGTH} characters required."
            )
        return cleaned

    @staticmethod
    async def upsert_user_resume(
        session: AsyncSession,
        *,
        user_id: UUID,
        file_name: str,
        resume_text: str,
        experience_years: int = 0,
    ) -> Resume:
        """
        Upsert one active resume per user.
        Existing resume is replaced in place.
        """
        normalized_file_name = Path(file_name).name or "resume.pdf"
        now = datetime.now(timezone.utc)

        existing = await ResumeRepository.get_latest_by_user(session, user_id)

        if existing is None:
            resume = Resume(
                user_id=user_id,
                file_name=normalized_file_name,
                resume_text=resume_text,
                experience_years=max(0, int(experience_years or 0)),
                resume_embedding=None,
                uploaded_at=now,
                processing_status="processing",
                processing_error=None,
                is_active=True,
            )
            resume = await ResumeRepository.create(session, resume)
        else:
            resume = existing
            resume.file_name = normalized_file_name
            resume.resume_text = resume_text
            resume.experience_years = max(0, int(experience_years or 0))
            resume.resume_embedding = None
            resume.processing_status = "processing"
            resume.processing_error = None
            resume.uploaded_at = now
            resume.is_active = True
            resume.updated_at = now

            # Replace extracted skills for this version of resume text.
            await ResumeRepository.clear_skills(session, resume.id)

        skill_names = await asyncio.to_thread(extract_skills, resume_text)
        for skill_name in sorted(set(skill_names)):
            await ResumeRepository.add_skill(
                session,
                resume_id=resume.id,
                skill_name=skill_name,
                skill_level="intermediate",
            )

        await session.commit()
        loaded = await ResumeRepository.refresh_with_relations(session, resume.id)
        if loaded is None:
            raise ValueError("Failed to load saved resume")
        return loaded

    @staticmethod
    async def complete_resume_embedding_and_match(
        session: AsyncSession,
        *,
        resume_id: UUID,
        limit: int = 20,
    ) -> dict:
        """
        Generate embedding for resume, persist status, and return top matches.
        """
        resume = await ResumeRepository.refresh_with_relations(session, resume_id)
        if resume is None:
            raise ValueError("Resume not found")

        try:
            embedding = await generate_embedding(resume.resume_text)
            normalized = ResumeMatchingService.normalize_embedding_dimension(embedding)

            resume.resume_embedding = normalized
            resume.processing_status = "completed"
            resume.processing_error = None
            resume.updated_at = datetime.now(timezone.utc)
            await session.commit()
            await session.refresh(resume)

            matches = await ResumeMatchingService.match_jobs_for_resume(
                session,
                resume_embedding=normalized,
                user_id=resume.user_id,
                limit=limit,
            )
            queue_summary = {"queued": 0, "skipped_existing": 0, "skipped_threshold": 0}
            try:
                from app.services.auto_apply_service import AutoApplyService

                queue_summary = await AutoApplyService.populate_queue_from_matches(
                    session,
                    user_id=resume.user_id,
                    resume_id=resume.id,
                    matches=matches,
                    threshold=None,
                    max_items=limit,
                )
            except Exception:  # noqa: BLE001
                logger.exception("resume_auto_apply_queue_population_failed resume_id=%s", resume.id)
            return {"resume": resume, "matches": matches, "queue_summary": queue_summary}
        except Exception as exc:
            await session.rollback()
            resume = await ResumeRepository.refresh_with_relations(session, resume_id)
            if resume is not None:
                resume.processing_status = "failed"
                resume.processing_error = str(exc)[:1000]
                resume.updated_at = datetime.now(timezone.utc)
                await session.commit()
            logger.exception("resume_embedding_and_matching_failed resume_id=%s", resume_id)
            raise

    @staticmethod
    async def create_resume(
        session: AsyncSession,
        user_id: UUID,
        file_path: str,
        experience_years: int,
    ) -> Resume | None:
        """
        Backward-compatible API used by legacy routes.
        """
        path = Path(file_path)
        try:
            file_bytes = await asyncio.to_thread(path.read_bytes)
            resume_text = await ResumeService.extract_resume_text(path.name, file_bytes)
            resume = await ResumeService.upsert_user_resume(
                session,
                user_id=user_id,
                file_name=path.name,
                resume_text=resume_text,
                experience_years=experience_years,
            )
            return resume
        except Exception:
            logger.exception("legacy_create_resume_failed file_path=%s", file_path)
            await session.rollback()
            return None

    @staticmethod
    async def get_resume(
        session: AsyncSession,
        resume_id: UUID,
        user_id: UUID,
    ) -> Resume | None:
        """Get resume by ID with ownership check."""
        return await ResumeRepository.get_by_id_for_user(
            session,
            resume_id=resume_id,
            user_id=user_id,
        )

    @staticmethod
    async def get_user_resumes(
        session: AsyncSession,
        user_id: UUID,
    ) -> list[Resume]:
        """Get all resumes for a user."""
        return await ResumeRepository.list_by_user(session, user_id)

    @staticmethod
    async def update_resume(
        session: AsyncSession,
        resume_id: UUID,
        user_id: UUID,
        update_data: ResumeUpdate,
    ) -> Resume | None:
        """Update editable resume metadata."""
        resume = await ResumeService.get_resume(session, resume_id, user_id)
        if not resume:
            return None

        update_dict = update_data.model_dump(exclude_unset=True)
        for key, value in update_dict.items():
            setattr(resume, key, value)

        resume.updated_at = datetime.now(timezone.utc)
        await session.commit()
        loaded = await ResumeRepository.refresh_with_relations(session, resume.id)
        return loaded

    @staticmethod
    async def delete_resume(
        session: AsyncSession,
        resume_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Delete resume."""
        resume = await ResumeService.get_resume(session, resume_id, user_id)
        if not resume:
            return False

        await ResumeRepository.delete(session, resume)
        await session.commit()
        return True

    @staticmethod
    async def get_active_resume(
        session: AsyncSession,
        user_id: UUID,
    ) -> Resume | None:
        """Get active resume for user."""
        resumes = await ResumeRepository.list_by_user(session, user_id)
        for resume in resumes:
            if resume.is_active:
                return resume
        return None

    @staticmethod
    async def update_embedding(
        session: AsyncSession,
        resume_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Regenerate resume embedding and mark completed."""
        resume = await ResumeService.get_resume(session, resume_id, user_id)
        if not resume:
            return False

        try:
            result = await ResumeService.complete_resume_embedding_and_match(
                session,
                resume_id=resume.id,
                limit=20,
            )
            return bool(result.get("resume"))
        except Exception:
            return False
