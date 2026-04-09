"""
Subscription plan and quota enforcement service.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import User


class QuotaAction(str, Enum):
    DISCOVERY = "discovery"
    AUTO_APPLY = "auto_apply"


@dataclass(frozen=True, slots=True)
class PlanLimits:
    discovery_per_day: int
    auto_apply_per_day: int
    advanced_analytics: bool


class QuotaService:
    """Quota checks and consumption for plan-gated actions."""

    @staticmethod
    def normalize_plan(plan: str | None) -> str:
        if not plan:
            return "FREE"
        normalized = plan.strip().upper()
        return normalized if normalized in {"FREE", "PRO"} else "FREE"

    @staticmethod
    def get_plan_limits(plan: str | None) -> PlanLimits:
        settings = get_settings()
        normalized = QuotaService.normalize_plan(plan)
        if normalized == "PRO":
            return PlanLimits(
                discovery_per_day=settings.PRO_DAILY_DISCOVERY_LIMIT,
                auto_apply_per_day=settings.PRO_DAILY_AUTO_APPLY_LIMIT,
                advanced_analytics=True,
            )
        return PlanLimits(
            discovery_per_day=settings.FREE_DAILY_DISCOVERY_LIMIT,
            auto_apply_per_day=settings.FREE_DAILY_AUTO_APPLY_LIMIT,
            advanced_analytics=False,
        )

    @staticmethod
    async def reset_quotas_if_due(
        session: AsyncSession,
        user: User,
        *,
        now: datetime | None = None,
        commit: bool = True,
    ) -> bool:
        current_time = now or datetime.now(timezone.utc)
        reset_at = user.quota_reset_date
        if reset_at is None:
            should_reset = True
        else:
            if reset_at.tzinfo is None:
                reset_at = reset_at.replace(tzinfo=timezone.utc)
            should_reset = reset_at.date() < current_time.date()

        if not should_reset:
            return False

        user.discovery_quota_used = 0
        user.auto_apply_quota_used = 0
        user.quota_reset_date = current_time
        if commit:
            await session.commit()
            await session.refresh(user)
        return True

    @staticmethod
    def get_remaining(user: User, action: QuotaAction) -> int:
        limits = QuotaService.get_plan_limits(user.subscription_plan)
        if action == QuotaAction.DISCOVERY:
            return max(limits.discovery_per_day - int(user.discovery_quota_used or 0), 0)
        return max(limits.auto_apply_per_day - int(user.auto_apply_quota_used or 0), 0)

    @staticmethod
    async def has_quota(
        session: AsyncSession,
        user: User,
        action: QuotaAction,
        *,
        required: int = 1,
    ) -> tuple[bool, int]:
        await QuotaService.reset_quotas_if_due(session, user, commit=True)
        remaining = QuotaService.get_remaining(user, action)
        return remaining >= required, remaining

    @staticmethod
    async def consume_quota(
        session: AsyncSession,
        user: User,
        action: QuotaAction,
        *,
        amount: int = 1,
        commit: bool = True,
    ) -> bool:
        if amount <= 0:
            return True

        has_quota, _ = await QuotaService.has_quota(
            session=session,
            user=user,
            action=action,
            required=amount,
        )
        if not has_quota:
            return False

        if action == QuotaAction.DISCOVERY:
            user.discovery_quota_used = int(user.discovery_quota_used or 0) + amount
        else:
            user.auto_apply_quota_used = int(user.auto_apply_quota_used or 0) + amount

        if commit:
            await session.commit()
            await session.refresh(user)
        return True

    @staticmethod
    def can_access_advanced_analytics(user: User) -> bool:
        limits = QuotaService.get_plan_limits(user.subscription_plan)
        return limits.advanced_analytics
