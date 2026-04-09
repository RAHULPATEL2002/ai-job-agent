"""
Resume model: Store user resumes with embeddings.
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

from app.models.base import BaseModel


class Resume(BaseModel):
    """Resume model with embedding support."""

    __tablename__ = "resumes"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    file_name = Column(String(500), nullable=False)
    resume_text = Column(Text, nullable=False)
    experience_years = Column(Integer, default=0, nullable=False)
    resume_embedding = Column(Vector(1536), nullable=True)  # 1536 dims for text-embedding-3-small
    uploaded_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    processing_status = Column(String(20), default="processing", nullable=False)
    processing_error = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    # Relationships
    user = relationship("User", back_populates="resumes", lazy="selectin")
    skills = relationship(
        "ResumeSkill",
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    applications = relationship(
        "Application",
        back_populates="resume",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    # Indexes
    __table_args__ = (
        Index("ix_resumes_user_id", "user_id"),
        Index("ix_resumes_is_active", "is_active"),
        Index("ix_resumes_uploaded_at", "uploaded_at"),
        Index("ix_resumes_processing_status", "processing_status"),
    )

    # Backward-compatible accessors for legacy callsites.
    @property
    def file_url(self) -> str:
        return self.file_name

    @file_url.setter
    def file_url(self, value: str) -> None:
        self.file_name = value

    @property
    def raw_text(self) -> str:
        return self.resume_text

    @raw_text.setter
    def raw_text(self, value: str) -> None:
        self.resume_text = value

    @property
    def has_embedding(self) -> bool:
        return self.resume_embedding is not None

    def __repr__(self) -> str:
        return f"<Resume(id={self.id}, user_id={self.user_id})>"


class ResumeSkill(BaseModel):
    """Skills extracted from resume."""
    __tablename__ = "resume_skills"

    resume_id = Column(UUID(as_uuid=True), ForeignKey("resumes.id"), nullable=False, index=True)
    skill_name = Column(String(255), nullable=False)
    skill_level = Column(String(50), default="intermediate", nullable=False)  # beginner, intermediate, expert

    # Relationships
    resume = relationship("Resume", back_populates="skills", lazy="selectin")

    # Indexes
    __table_args__ = (
        Index("ix_resume_skills_resume_id", "resume_id"),
        Index("ix_resume_skills_skill_name", "skill_name"),
    )

    def __repr__(self) -> str:
        return f"<ResumeSkill(skill={self.skill_name}, level={self.skill_level})>"
