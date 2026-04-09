"""
Referral model: Track referrals and networking contacts.
"""

from sqlalchemy import Column, String, DateTime, Float, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.models.base import BaseModel


class Referral(BaseModel):
    """Referral tracking model."""
    __tablename__ = "referrals"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id"), nullable=False, index=True)
    referred_job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id"), nullable=True, index=True)
    contact_name = Column(String(255), nullable=False)
    contact_email = Column(String(255), nullable=True)
    contact_link = Column(String(500), nullable=True)  # LinkedIn profile, etc.
    status = Column(
        String(50),
        default="requested",
        nullable=False,
    )  # requested, replied, agreed, rejected, referred
    referral_status = Column(
        String(50),
        default="pending",
        nullable=False,
    )  # pending, contacted, interviewed, rejected
    next_followup_date = Column(DateTime(timezone=True), nullable=True)
    followup_notes = Column(String(1000), nullable=True)
    conversion_stage = Column(String(100), nullable=True)  # pending, interview, offer, hired, rejected
    referral_price_inr = Column(Float, nullable=True)
    payment_status = Column(String(30), default="pending", nullable=False)  # pending, initiated, paid, failed
    payment_method = Column(String(30), default="upi", nullable=False)  # upi, bank_transfer, wallet
    upi_id = Column(String(255), nullable=True)
    payment_reference = Column(String(255), nullable=True)
    paid_at = Column(DateTime(timezone=True), nullable=True)
    message_template = Column(String(1000), nullable=True)
    last_contact_at = Column(DateTime, nullable=True)
    notes = Column(String(1000), nullable=True)

    # Relationships
    user = relationship("User", back_populates="referrals", lazy="selectin")
    job = relationship(
        "Job",
        back_populates="referrals",
        foreign_keys=[job_id],
        lazy="selectin",
    )
    referred_job = relationship("Job", foreign_keys=[referred_job_id], lazy="selectin")

    # Indexes
    __table_args__ = (
        Index("ix_referrals_user_id", "user_id"),
        Index("ix_referrals_job_id", "job_id"),
        Index("ix_referrals_referred_job_id", "referred_job_id"),
        Index("ix_referrals_status", "status"),
        Index("ix_referrals_referral_status", "referral_status"),
        Index("ix_referrals_next_followup_date", "next_followup_date"),
        Index("ix_referrals_conversion_stage", "conversion_stage"),
        Index("ix_referrals_payment_status", "payment_status"),
        Index("ix_referrals_payment_method", "payment_method"),
        Index("ix_referrals_paid_at", "paid_at"),
    )

    def __repr__(self) -> str:
        return f"<Referral(user={self.user_id}, job={self.job_id}, contact={self.contact_name})>"
