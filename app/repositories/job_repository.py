"""
Job repository with eager-loading-safe query methods.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Job
from app.repositories.query_utils import fetch_with_relations


class JobRepository:
    """Data-access methods for jobs."""

    @staticmethod
    async def get_recent_jobs(db: AsyncSession, *, limit: int = 20) -> list[Job]:
        queries = [
            select(Job)
            .options(selectinload(Job.source))
            .where(
                Job.is_active.is_(True),
                or_(Job.job_country == "India", Job.job_country.is_(None)),
            )
            .order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
            .limit(limit),
            select(Job)
            .options(selectinload(Job.source))
            .where(Job.is_active.is_(True))
            .order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
            .limit(limit),
            select(Job)
            .options(selectinload(Job.source))
            .where(or_(Job.job_country == "India", Job.job_country.is_(None)))
            .order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
            .limit(limit),
            select(Job)
            .options(selectinload(Job.source))
            .order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
            .limit(limit),
        ]
        for stmt in queries:
            jobs = await fetch_with_relations(db, stmt)
            if jobs:
                return jobs
        return []

    @staticmethod
    async def get_by_id(db: AsyncSession, job_id: UUID) -> Job | None:
        stmt = (
            select(Job)
            .options(selectinload(Job.source))
            .where(Job.id == job_id)
            .limit(1)
        )
        items = await fetch_with_relations(db, stmt)
        return items[0] if items else None

    @staticmethod
    async def count_all(db: AsyncSession) -> int:
        return int((await db.execute(select(func.count()).select_from(Job))).scalar_one() or 0)

    @staticmethod
    async def count_with_embeddings(db: AsyncSession) -> int:
        return int(
            (
                await db.execute(
                    select(func.count()).select_from(Job).where(Job.embedding.is_not(None))
                )
            ).scalar_one()
            or 0
        )

    @staticmethod
    async def list_jobs(
        db: AsyncSession,
        *,
        skip: int = 0,
        limit: int = 50,
        internship_mode: bool = False,
        include_inactive: bool = False,
        query: str | None = None,
        india_only: bool = False,
    ) -> list[Job]:
        filters = []
        if not include_inactive:
            filters.append(Job.is_active.is_(True))
        if internship_mode:
            filters.append(Job.is_internship.is_(True))
        if india_only:
            filters.append(or_(Job.job_country == "India", Job.job_country.is_(None)))
        if query:
            like_query = f"%{query.strip()}%"
            filters.append(
                or_(
                    Job.title.ilike(like_query),
                    Job.company.ilike(like_query),
                    Job.location.ilike(like_query),
                    Job.description.ilike(like_query),
                )
            )

        stmt = (
            select(Job)
            .options(selectinload(Job.source))
            .where(and_(*filters) if filters else True)
            .order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
            .offset(max(0, int(skip)))
            .limit(max(1, min(500, int(limit))))
        )
        return await fetch_with_relations(db, stmt)

    @staticmethod
    async def count_jobs(
        db: AsyncSession,
        *,
        internship_mode: bool = False,
        include_inactive: bool = False,
        query: str | None = None,
        india_only: bool = False,
    ) -> int:
        filters = []
        if not include_inactive:
            filters.append(Job.is_active.is_(True))
        if internship_mode:
            filters.append(Job.is_internship.is_(True))
        if india_only:
            filters.append(or_(Job.job_country == "India", Job.job_country.is_(None)))
        if query:
            like_query = f"%{query.strip()}%"
            filters.append(
                or_(
                    Job.title.ilike(like_query),
                    Job.company.ilike(like_query),
                    Job.location.ilike(like_query),
                    Job.description.ilike(like_query),
                )
            )

        stmt = (
            select(func.count())
            .select_from(Job)
            .where(and_(*filters) if filters else True)
        )
        return int((await db.execute(stmt)).scalar_one() or 0)
