"""
Referral management routes.
"""

import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_db_session
from app.models import User
from app.schemas.referral import (
    ReferralCreate,
    ReferralDashboardResponse,
    ReferralList,
    ReferralPaymentUpdate,
    ReferralResponse,
    ReferralStatusUpdate,
    ReferralTrackingStatusUpdate,
)
from app.services.referral_tracking_service import ReferralTrackingService
from app.services.referral_service import ReferralService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/referrals", tags=["referrals"])


@router.post("", response_model=ReferralResponse, status_code=status.HTTP_201_CREATED)
async def add_referral(
    referral_data: ReferralCreate,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ReferralResponse:
    """Add referral contact."""
    try:
        referral = await ReferralService.add_referral(
            session=session,
            user_id=current_user.id,
            referral_data=referral_data,
        )
        if referral is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to add referral",
            )
        return referral
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("add_referral_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add referral",
        ) from exc


@router.get("", response_model=List[ReferralList])
async def get_referrals(
    status_filter: str | None = Query(default=None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> List[ReferralList]:
    """Get user's referrals."""
    referrals = await ReferralService.get_user_referrals(
        session=session,
        user_id=current_user.id,
        status=status_filter,
    )
    return referrals[skip : skip + limit]


@router.get("/dashboard", response_model=ReferralDashboardResponse)
async def get_referral_dashboard(
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ReferralDashboardResponse:
    """Referral tracking dashboard KPIs."""
    data = await ReferralTrackingService.get_dashboard(
        session=session,
        user_id=current_user.id,
    )
    return ReferralDashboardResponse(**data)


@router.get("/{referral_id}", response_model=ReferralResponse)
async def get_referral(
    referral_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ReferralResponse:
    """Get referral by ID."""
    referral = await ReferralService.get_referral(
        session=session,
        referral_id=referral_id,
        user_id=current_user.id,
    )
    if referral is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referral not found",
        )
    return referral


@router.patch("/{referral_id}/status", response_model=ReferralResponse)
async def update_referral_status(
    referral_id: UUID,
    update_data: ReferralStatusUpdate,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ReferralResponse:
    """Update referral status."""
    try:
        referral = await ReferralService.update_referral_status(
            session=session,
            referral_id=referral_id,
            user_id=current_user.id,
            update_data=update_data,
        )
        if referral is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referral not found",
            )
        return referral
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("update_referral_status_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Update failed",
        ) from exc


@router.post("/{referral_id}/update-status", response_model=ReferralResponse)
async def update_referral_tracking_status(
    referral_id: UUID,
    update_data: ReferralTrackingStatusUpdate,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ReferralResponse:
    """Enterprise tracking status update endpoint."""
    referral = await ReferralTrackingService.update_tracking_status(
        session=session,
        referral_id=referral_id,
        user_id=current_user.id,
        update_data=update_data,
    )
    if referral is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referral not found",
        )
    return referral


@router.post("/{referral_id}/payment", response_model=ReferralResponse)
async def update_referral_payment(
    referral_id: UUID,
    update_data: ReferralPaymentUpdate,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> ReferralResponse:
    """Update referral payment details (UPI, status, amount, reference)."""
    referral = await ReferralService.update_referral_payment(
        session=session,
        referral_id=referral_id,
        user_id=current_user.id,
        update_data=update_data,
    )
    if referral is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referral not found",
        )
    return referral


@router.get("/{referral_id}/message", response_model=dict)
async def get_referral_message(
    referral_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Generate referral message."""
    try:
        message = await ReferralService.generate_referral_message(
            session=session,
            referral_id=referral_id,
            user_id=current_user.id,
        )
        if message is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referral not found",
            )
        return {"message": message}
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("generate_referral_message_error")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Message generation failed",
        ) from exc


@router.delete("/{referral_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_referral(
    referral_id: UUID,
    session: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    """Delete referral."""
    success = await ReferralService.delete_referral(
        session=session,
        referral_id=referral_id,
        user_id=current_user.id,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Referral not found",
        )
