"""
Referral tracking and follow-up management service.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models import Referral
from app.schemas.referral import ReferralTrackingStatusUpdate

logger = get_logger(__name__)


class ReferralTrackingService:
    """Enterprise referral tracking workflows."""

    LEGACY_STATUS_BY_TRACKING = {
        "pending": "requested",
        "contacted": "replied",
        "interviewed": "referred",
        "rejected": "rejected",
    }

    @staticmethod
    async def get_dashboard(session: AsyncSession, user_id: UUID) -> dict:
        """Build referral KPI summary for dashboard."""
        query = select(Referral).where(Referral.user_id == user_id)
        referrals = (await session.execute(query)).scalars().all()

        by_referral_status: dict[str, int] = {}
        by_conversion_stage: dict[str, int] = {}
        due_count = 0
        now = datetime.now(timezone.utc)

        for referral in referrals:
            referral_status = referral.referral_status or "pending"
            by_referral_status[referral_status] = by_referral_status.get(referral_status, 0) + 1

            conversion_stage = referral.conversion_stage or "pending"
            by_conversion_stage[conversion_stage] = by_conversion_stage.get(conversion_stage, 0) + 1

            followup_at = referral.next_followup_date
            if followup_at and followup_at.tzinfo is None:
                followup_at = followup_at.replace(tzinfo=timezone.utc)
            if followup_at and followup_at <= now:
                due_count += 1

        return {
            "total_referrals": len(referrals),
            "by_referral_status": by_referral_status,
            "by_conversion_stage": by_conversion_stage,
            "followups_due_today": due_count,
        }

    @staticmethod
    async def update_tracking_status(
        session: AsyncSession,
        referral_id: UUID,
        user_id: UUID,
        update_data: ReferralTrackingStatusUpdate,
    ) -> Optional[Referral]:
        """Update tracking fields for one referral."""
        query = select(Referral).where(
            and_(
                Referral.id == referral_id,
                Referral.user_id == user_id,
            )
        )
        referral = (await session.execute(query)).scalar_one_or_none()
        if referral is None:
            return None

        referral.referral_status = update_data.referral_status
        referral.status = ReferralTrackingService.LEGACY_STATUS_BY_TRACKING.get(
            update_data.referral_status,
            referral.status,
        )
        if update_data.next_followup_date is not None:
            referral.next_followup_date = update_data.next_followup_date
        if update_data.followup_notes is not None:
            referral.followup_notes = update_data.followup_notes
        if update_data.conversion_stage is not None:
            referral.conversion_stage = update_data.conversion_stage

        referral.last_contact_at = datetime.utcnow()
        referral.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(referral)
        logger.info("referral_tracking_updated referral_id=%s user_id=%s", referral_id, user_id)
        return referral

    @staticmethod
    async def get_due_followups(
        session: AsyncSession,
        *,
        as_of: Optional[datetime] = None,
        user_id: Optional[UUID] = None,
    ) -> list[Referral]:
        """Get referrals that require follow-up."""
        reference_time = as_of or datetime.now(timezone.utc)
        query = select(Referral).where(
            and_(
                Referral.next_followup_date.is_not(None),
                Referral.next_followup_date <= reference_time,
                Referral.referral_status.in_(["pending", "contacted"]),
            )
        )
        if user_id is not None:
            query = query.where(Referral.user_id == user_id)
        return (await session.execute(query)).scalars().all()

    @staticmethod
    async def process_due_followups(
        session: AsyncSession,
        *,
        as_of: Optional[datetime] = None,
        user_id: Optional[UUID] = None,
    ) -> dict:
        """Process due follow-ups and update tracking metadata."""
        due_referrals = await ReferralTrackingService.get_due_followups(
            session=session,
            as_of=as_of,
            user_id=user_id,
        )

        processed = 0
        notified = 0
        now = datetime.now(timezone.utc)
        next_followup = now + timedelta(days=7)

        for referral in due_referrals:
            notified += 1
            processed += 1

            referral.referral_status = "contacted"
            referral.status = "replied"
            referral.last_contact_at = datetime.utcnow()
            referral.next_followup_date = next_followup

            note_prefix = f"[AUTO-FOLLOWUP {now.date().isoformat()}] Reminder sent."
            if referral.followup_notes:
                referral.followup_notes = f"{referral.followup_notes}\n{note_prefix}"
            else:
                referral.followup_notes = note_prefix

        if processed:
            await session.commit()

        logger.info(
            "referral_followups_processed processed=%s notified=%s user_id=%s",
            processed,
            notified,
            user_id,
        )
        return {
            "status": "completed",
            "processed": processed,
            "notifications_sent": notified,
        }
