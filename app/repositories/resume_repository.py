"""
Resume repository with async-safe eager loading patterns.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Resume, ResumeSkill
from app.repositories.query_utils import fetch_with_relations


class ResumeRepository:
    """Data-access methods for resume aggregates."""

    @staticmethod
    async def list_by_user(db: AsyncSession, user_id: UUID) -> list[Resume]:
        stmt = (
            select(Resume)
            .options(selectinload(Resume.skills))
            .where(Resume.user_id == user_id)
            .order_by(Resume.uploaded_at.desc(), Resume.updated_at.desc())
        )
        return await fetch_with_relations(db, stmt)

    @staticmethod
    async def get_by_id_for_user(
        db: AsyncSession,
        *,
        resume_id: UUID,
        user_id: UUID,
    ) -> Resume | None:
        stmt = (
            select(Resume)
            .options(selectinload(Resume.skills))
            .where(Resume.id == resume_id, Resume.user_id == user_id)
        )
        items = await fetch_with_relations(db, stmt)
        return items[0] if items else None

    @staticmethod
    async def get_latest_by_user(db: AsyncSession, user_id: UUID) -> Resume | None:
        stmt = (
            select(Resume)
            .options(selectinload(Resume.skills))
            .where(Resume.user_id == user_id)
            .order_by(Resume.uploaded_at.desc(), Resume.updated_at.desc())
            .limit(1)
        )
        items = await fetch_with_relations(db, stmt)
        return items[0] if items else None

    @staticmethod
    async def create(db: AsyncSession, resume: Resume) -> Resume:
        db.add(resume)
        await db.flush()
        await db.refresh(resume)
        return resume

    @staticmethod
    async def clear_skills(db: AsyncSession, resume_id: UUID) -> None:
        await db.execute(delete(ResumeSkill).where(ResumeSkill.resume_id == resume_id))

    @staticmethod
    async def add_skill(db: AsyncSession, *, resume_id: UUID, skill_name: str, skill_level: str = "intermediate") -> None:
        db.add(
            ResumeSkill(
                resume_id=resume_id,
                skill_name=skill_name,
                skill_level=skill_level,
            )
        )

    @staticmethod
    async def delete(db: AsyncSession, resume: Resume) -> None:
        await db.delete(resume)

    @staticmethod
    async def refresh_with_relations(db: AsyncSession, resume_id: UUID) -> Resume | None:
        stmt = (
            select(Resume)
            .options(selectinload(Resume.skills))
            .where(Resume.id == resume_id)
        )
        items = await fetch_with_relations(db, stmt)
        return items[0] if items else None
