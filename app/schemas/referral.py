"""
Referral schemas.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl


class ReferralBase(BaseModel):
    """Base referral schema."""

    contact_name: str = Field(..., min_length=1, max_length=255)
    contact_email: Optional[EmailStr] = None
    contact_link: Optional[HttpUrl] = None
    notes: Optional[str] = None
    referred_job_id: Optional[UUID] = None
    next_followup_date: Optional[datetime] = None
    followup_notes: Optional[str] = None
    conversion_stage: Optional[str] = None
    referral_price_inr: Optional[float] = Field(default=None, ge=0.0)
    payment_method: Optional[str] = Field(default="upi", max_length=30)
    upi_id: Optional[str] = Field(default=None, max_length=255)


class ReferralCreate(ReferralBase):
    """Referral creation schema."""

    job_id: UUID


class ReferralResponse(ReferralBase):
    """Referral response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    job_id: UUID
    status: str
    referral_status: str
    payment_status: str
    payment_reference: Optional[str] = None
    paid_at: Optional[datetime] = None
    last_contact_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class ReferralStatusUpdate(BaseModel):
    """Legacy referral status update schema."""

    status: str = Field(
        ...,
        pattern="^(requested|replied|agreed|rejected|referred)$",
    )
    notes: Optional[str] = None


class ReferralTrackingStatusUpdate(BaseModel):
    """Enterprise referral tracking status update."""

    referral_status: str = Field(
        ...,
        pattern="^(pending|contacted|interviewed|rejected)$",
    )
    next_followup_date: Optional[datetime] = None
    followup_notes: Optional[str] = None
    conversion_stage: Optional[str] = None


class ReferralList(BaseModel):
    """Referral list response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_id: UUID
    referred_job_id: Optional[UUID] = None
    contact_name: str
    status: str
    referral_status: str
    referral_price_inr: Optional[float] = None
    payment_status: str
    payment_method: str
    paid_at: Optional[datetime] = None
    next_followup_date: Optional[datetime] = None
    conversion_stage: Optional[str] = None
    created_at: datetime


class ReferralPaymentUpdate(BaseModel):
    """Referral payment update payload."""

    payment_status: str = Field(..., pattern="^(pending|initiated|paid|failed)$")
    payment_method: Optional[str] = Field(default=None, max_length=30)
    upi_id: Optional[str] = Field(default=None, max_length=255)
    payment_reference: Optional[str] = Field(default=None, max_length=255)
    referral_price_inr: Optional[float] = Field(default=None, ge=0.0)


class ReferralDashboardResponse(BaseModel):
    """Aggregated referral dashboard response."""

    total_referrals: int
    by_referral_status: dict[str, int]
    by_conversion_stage: dict[str, int]
    followups_due_today: int
