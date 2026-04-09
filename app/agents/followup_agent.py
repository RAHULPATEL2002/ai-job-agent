"""
Follow-up agent for referral follow-up reminders.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.services.referral_tracking_service import ReferralTrackingService

logger = get_logger(__name__)


class FollowupAgent:
    """Autonomous agent for referral follow-up workflows."""

    async def run_referral_followups(
        self,
        session: AsyncSession,
        *,
        user_id: UUID | None = None,
    ) -> dict:
        """Process due referral follow-ups and update tracking records."""
        try:
            logger.info("referral_followup_run_started user_id=%s", user_id)
            result = await ReferralTrackingService.process_due_followups(
                session=session,
                as_of=datetime.now(timezone.utc),
                user_id=user_id,
            )
            logger.info(
                "referral_followup_run_completed user_id=%s processed=%s",
                user_id,
                result.get("processed"),
            )
            return result
        except Exception as exc:
            logger.exception("referral_followup_run_failed user_id=%s error=%s", user_id, exc)
            raise

    async def send_followups(self, user_id: UUID) -> dict:
        """
        Backward-compatible method retained for existing call-sites.
        New workflow uses run_referral_followups with an injected session.
        """
        return {
            "user_id": str(user_id),
            "status": "queued",
            "detail": "Use run_referral_followups task for tracked follow-up execution.",
        }
