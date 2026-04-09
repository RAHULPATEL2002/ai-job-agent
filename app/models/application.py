"""
Application tracking model: CRM-style application history.
"""

from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.models.base import BaseModel


class Application(BaseModel):
    """Job application tracking."""
    __tablename__ = "applications"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    job_id = Column(UUID(as_uuid=True), ForeignKey("jobs.id"), nullable=False, index=True)
    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id"), nullable=False, index=True)
    match_score = Column(Float, default=0.0, nullable=False)
    skill_match_score = Column(Float, default=0.0, nullable=False)
    embedding_similarity = Column(Float, default=0.0, nullable=False)
    experience_score = Column(Float, default=0.0, nullable=False)
    location_score = Column(Float, default=0.0, nullable=False)
    final_match_score = Column(Float, default=0.0, nullable=False)
    status = Column(
        String(50),
        default="queued",
        nullable=False,
    )  # queued, processing, submitted, failed, applied, auto_applied, viewed, interview, rejected, offer, accepted
    applied_at = Column(DateTime, nullable=True)
    submitted_at = Column(DateTime, nullable=True)
    notes = Column(String(1000), nullable=True)
    confirmation_screenshot_path = Column(String(1000), nullable=True)
    error_message = Column(Text, nullable=True)
    ats_platform = Column(String(50), nullable=True)
    tailored_summary = Column(Text, nullable=True)
    cover_letter = Column(Text, nullable=True)
    auto_applied_at = Column(DateTime, nullable=True)

    # Relationships
    user = relationship("User", back_populates="applications", lazy="selectin")
    job = relationship("Job", back_populates="applications", lazy="selectin")
    resume = relationship("Resume", back_populates="applications", lazy="selectin")

    # Indexes
    __table_args__ = (
        Index("ix_applications_user_id", "user_id"),
        Index("ix_applications_job_id", "job_id"),
        Index("ix_applications_status", "status"),
        Index("ix_applications_user_job", "user_id", "job_id"),
        Index("ix_applications_auto_applied_at", "auto_applied_at"),
        Index("ix_applications_submitted_at", "submitted_at"),
        Index("ix_applications_ats_platform", "ats_platform"),
        Index("ix_applications_final_match_score", "final_match_score"),
    )

    def __repr__(self) -> str:
        return f"<Application(user={self.user_id}, job={self.job_id}, status={self.status})>"
