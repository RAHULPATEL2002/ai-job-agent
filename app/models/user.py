"""
User model: Core user data with auth integration.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, DateTime, Index, Integer, String
from sqlalchemy.orm import relationship

from app.models.base import BaseModel


class User(BaseModel):
    """User account model."""
    __tablename__ = "users"

    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    auth_provider = Column(String(50), default="local", nullable=False)  # local, google, github
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    preferred_country = Column(String(100), default="India", nullable=False)
    preferred_cities = Column(JSON, default=list, nullable=False)
    internship_only = Column(Boolean, default=False, nullable=False)
    is_fresher = Column(Boolean, default=True, nullable=False)
    is_student = Column(Boolean, default=False, nullable=False)
    total_experience_years = Column(Integer, default=0, nullable=False)
    expected_salary_inr = Column(Integer, nullable=True)
    preferred_work_mode = Column(String(20), default="hybrid", nullable=False)  # remote, hybrid, onsite
    subscription_plan = Column(String(20), default="FREE", nullable=False)
    discovery_quota_used = Column(Integer, default=0, nullable=False)
    auto_apply_quota_used = Column(Integer, default=0, nullable=False)
    quota_reset_date = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationships
    resumes = relationship(
        "Resume",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    applications = relationship(
        "Application",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    referrals = relationship(
        "Referral",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    agent_runs = relationship(
        "AgentRun",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    # Indexes
    __table_args__ = (
        Index("ix_users_email", "email"),
        Index("ix_users_auth_provider", "auth_provider"),
        Index("ix_users_preferred_country", "preferred_country"),
        Index("ix_users_internship_only", "internship_only"),
        Index("ix_users_is_fresher", "is_fresher"),
        Index("ix_users_is_student", "is_student"),
        Index("ix_users_preferred_work_mode", "preferred_work_mode"),
        Index("ix_users_subscription_plan", "subscription_plan"),
        Index("ix_users_quota_reset_date", "quota_reset_date"),
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email})>"
