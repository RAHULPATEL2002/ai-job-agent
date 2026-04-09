"""
Authentication service.
"""

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import create_token_pair, hash_password, verify_password
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserCreate, UserLogin, UserUpdate

logger = logging.getLogger(__name__)
settings = get_settings()


class AuthService:
    """Business logic for authentication and profile operations."""

    @staticmethod
    async def register_user(
        session: AsyncSession,
        user_data: UserCreate,
    ) -> Optional[User]:
        if await UserRepository.get_by_email(session, user_data.email):
            return None

        user = User(
            name=user_data.name,
            email=user_data.email,
            hashed_password=hash_password(user_data.password),
            auth_provider="local",
            preferred_country="India",
            preferred_cities=[],
            internship_only=False,
            is_fresher=True,
            is_student=False,
            total_experience_years=0,
            expected_salary_inr=None,
            preferred_work_mode="hybrid",
            subscription_plan=settings.DEFAULT_SUBSCRIPTION_PLAN,
            discovery_quota_used=0,
            auto_apply_quota_used=0,
            quota_reset_date=datetime.now(timezone.utc),
        )
        await UserRepository.create(session, user)
        await session.commit()
        logger.info("Registered new user email=%s", user.email)
        return user

    @staticmethod
    async def login_user(
        session: AsyncSession,
        credentials: UserLogin,
    ) -> Optional[User]:
        user = await UserRepository.get_by_email(session, credentials.email)

        if not user or not verify_password(credentials.password, user.hashed_password):
            return None
        if not user.is_active:
            return None
        return user

    @staticmethod
    def create_user_tokens(user_id: str):
        return create_token_pair(user_id)

    @staticmethod
    async def update_user_profile(
        session: AsyncSession,
        user: User,
        update_data: UserUpdate,
    ) -> Optional[User]:
        update_dict = update_data.model_dump(exclude_unset=True)

        if "email" in update_dict:
            if await UserRepository.email_exists_for_other(
                session,
                email=update_dict["email"],
                user_id=user.id,
            ):
                return None

        for key, value in update_dict.items():
            setattr(user, key, value)

        await session.commit()
        await session.refresh(user)
        return user
