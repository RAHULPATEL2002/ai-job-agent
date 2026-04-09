"""
Referral service: Manage networking referrals.
"""

import logging
from uuid import UUID
from typing import List, Optional
from datetime import datetime, timezone

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Referral, Job
from app.schemas.referral import ReferralCreate, ReferralPaymentUpdate, ReferralStatusUpdate

logger = logging.getLogger(__name__)


class ReferralService:
    """Handle referral tracking."""

    @staticmethod
    async def add_referral(
        session: AsyncSession,
        user_id: UUID,
        referral_data: ReferralCreate,
    ) -> Optional[Referral]:
        """Add referral contact."""
        try:
            referral = Referral(
                user_id=user_id,
                job_id=referral_data.job_id,
                referred_job_id=referral_data.referred_job_id,
                contact_name=referral_data.contact_name,
                contact_email=referral_data.contact_email,
                contact_link=str(referral_data.contact_link) if referral_data.contact_link else None,
                status="requested",
                referral_status="pending",
                referral_price_inr=referral_data.referral_price_inr,
                payment_status="pending",
                payment_method=(referral_data.payment_method or "upi"),
                upi_id=referral_data.upi_id,
                next_followup_date=referral_data.next_followup_date,
                followup_notes=referral_data.followup_notes,
                conversion_stage=referral_data.conversion_stage,
                notes=referral_data.notes,
            )

            session.add(referral)
            await session.commit()
            logger.info(f"Added referral {referral.id} for user {user_id}")
            return referral

        except Exception as e:
            logger.error(f"Error adding referral: {e}")
            await session.rollback()
            return None

    @staticmethod
    async def get_referral(
        session: AsyncSession,
        referral_id: UUID,
        user_id: UUID,
    ) -> Optional[Referral]:
        """Get referral (with user ownership check)."""
        query = select(Referral).where(
            and_(
                Referral.id == referral_id,
                Referral.user_id == user_id,
            )
        )
        result = await session.execute(query)
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_referrals(
        session: AsyncSession,
        user_id: UUID,
        status: Optional[str] = None,
    ) -> List[Referral]:
        """Get user's referrals."""
        query = select(Referral).where(Referral.user_id == user_id)

        if status:
            query = query.where(Referral.status == status)

        query = query.order_by(Referral.created_at.desc())
        result = await session.execute(query)
        return result.scalars().all()

    @staticmethod
    async def update_referral_status(
        session: AsyncSession,
        referral_id: UUID,
        user_id: UUID,
        update_data: ReferralStatusUpdate,
    ) -> Optional[Referral]:
        """Update referral status."""
        referral = await ReferralService.get_referral(session, referral_id, user_id)
        if not referral:
            return None

        referral.status = update_data.status
        status_map = {
            "requested": "pending",
            "replied": "contacted",
            "agreed": "interviewed",
            "referred": "interviewed",
            "rejected": "rejected",
        }
        referral.referral_status = status_map.get(update_data.status, referral.referral_status)
        if update_data.notes:
            referral.notes = update_data.notes

        referral.last_contact_at = datetime.utcnow()
        referral.updated_at = datetime.utcnow()
        await session.commit()
        logger.info(f"Updated referral {referral_id} status to {update_data.status}")
        return referral

    @staticmethod
    async def update_referral_payment(
        session: AsyncSession,
        referral_id: UUID,
        user_id: UUID,
        update_data: ReferralPaymentUpdate,
    ) -> Optional[Referral]:
        """Update payment metadata for a referral workflow."""
        referral = await ReferralService.get_referral(session, referral_id, user_id)
        if not referral:
            return None

        referral.payment_status = update_data.payment_status
        if update_data.payment_method is not None:
            referral.payment_method = update_data.payment_method
        if update_data.upi_id is not None:
            referral.upi_id = update_data.upi_id
        if update_data.payment_reference is not None:
            referral.payment_reference = update_data.payment_reference
        if update_data.referral_price_inr is not None:
            referral.referral_price_inr = update_data.referral_price_inr
        if update_data.payment_status == "paid":
            referral.paid_at = datetime.now(timezone.utc)
        referral.updated_at = datetime.utcnow()
        await session.commit()
        return referral

    @staticmethod
    async def get_referral_for_job(
        session: AsyncSession,
        user_id: UUID,
        job_id: UUID,
    ) -> List[Referral]:
        """Get referrals for a specific job."""
        query = select(Referral).where(
            and_(
                Referral.user_id == user_id,
                Referral.job_id == job_id,
            )
        )
        result = await session.execute(query)
        return result.scalars().all()

    @staticmethod
    async def delete_referral(
        session: AsyncSession,
        referral_id: UUID,
        user_id: UUID,
    ) -> bool:
        """Delete referral."""
        referral = await ReferralService.get_referral(session, referral_id, user_id)
        if not referral:
            return False

        await session.delete(referral)
        await session.commit()
        logger.info(f"Deleted referral {referral_id}")
        return True

    @staticmethod
    async def generate_referral_message(
        session: AsyncSession,
        referral_id: UUID,
        user_id: UUID,
    ) -> Optional[str]:
        """Generate AI referral message (stub for LLM integration)."""
        referral = await ReferralService.get_referral(session, referral_id, user_id)
        if not referral:
            return None

        # Get job details
        job_query = select(Job).where(Job.id == referral.job_id)
        result = await session.execute(job_query)
        job = result.scalar_one_or_none()

        if not job:
            return None

        # Generate template message (to be enhanced with LLM)
        message = f"""
Hi {referral.contact_name},

I hope this message finds you well. I noticed there's an opening for a {job.title} position at {job.company}.

Given your expertise and network at {job.company}, I was wondering if you might know someone who would be a great fit for this role. I believe my experience in [relevant skills] would align well with the job requirements.

Would you be open to referring me or providing any insights about the role?

Thank you for your time and consideration.

Best regards
"""
        return message.strip()
