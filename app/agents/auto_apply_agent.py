"""
Auto apply agent delegating to the production auto-apply service.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.automation.handlers.base_handler import ApplyMode
from app.services.auto_apply_service import AutoApplyService


class AutoApplyAgent:
    """Thin orchestration wrapper kept for compatibility with existing tasks."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.service = AutoApplyService(session)

    async def auto_apply(
        self,
        *,
        user_id: UUID,
        threshold: float | None = None,
        max_applications: int | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        resolved_mode = ApplyMode.FULLY_AUTO if (mode or "").lower() == "fully_auto" else ApplyMode.ASSISTED
        return await self.service.run(
            user_id=user_id,
            mode=resolved_mode,
            threshold=float(threshold if threshold is not None else 0.72),
            max_applications=int(max_applications if max_applications is not None else 10),
        )
