"""
User repository.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


class UserRepository:
    """Data-access methods for users."""

    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: UUID | str) -> User | None:
        return await db.get(User, user_id)

    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> User | None:
        query = select(User).where(User.email == email)
        return (await db.execute(query)).scalar_one_or_none()

    @staticmethod
    async def email_exists_for_other(db: AsyncSession, *, email: str, user_id: UUID) -> bool:
        query = select(User).where(User.email == email, User.id != user_id)
        return (await db.execute(query)).scalar_one_or_none() is not None

    @staticmethod
    async def create(db: AsyncSession, user: User) -> User:
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return user
