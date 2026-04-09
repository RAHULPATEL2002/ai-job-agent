"""
Job source and job posting models used by ingestion + semantic matching.
"""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector

from app.models.base import BaseModel


class JobSource(BaseModel):
    """External source metadata (LinkedIn, Indeed, etc)."""

    __tablename__ = "job_sources"

    name = Column(String(255), nullable=False, unique=True)
    base_url = Column(String(500), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    jobs = relationship(
        "Job",
        back_populates="source",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_job_sources_name", "name"),
        Index("ix_job_sources_is_active", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<JobSource(name={self.name})>"


class Job(BaseModel):
    """Job listing persisted with vector embedding."""

    __tablename__ = "jobs"

    source_id = Column(
        UUID(as_uuid=True),
        ForeignKey("job_sources.id"),
        nullable=False,
        index=True,
    )
    title = Column(String(500), nullable=False)
    company = Column(String(255), nullable=False)
    location = Column(String(255), nullable=True)
    description = Column(Text, nullable=False)
    job_url = Column(String(500), nullable=False, unique=True, index=True)
    external_id = Column(String(255), nullable=True)
    employment_type = Column(String(100), nullable=True)
    salary_range = Column(String(255), nullable=True)
    salary_min_inr = Column(Float, nullable=True)
    salary_max_inr = Column(Float, nullable=True)
    posted_at = Column(DateTime, nullable=True)
    source_name = Column(String(255), nullable=True)
    search_keyword = Column(String(255), nullable=True)
    search_location = Column(String(255), nullable=True)
    job_country = Column(String(100), nullable=True)
    job_city = Column(String(100), nullable=True)
    experience_min = Column(Float, nullable=True)
    experience_max = Column(Float, nullable=True)
    is_internship = Column(Boolean, default=False, nullable=False)
    is_fresher_friendly = Column(Boolean, default=False, nullable=False)
    is_verified_job = Column(Boolean, default=False, nullable=False)
    is_india_focused = Column(Boolean, default=False, nullable=False)
    is_india_job = Column(Boolean, default=False, nullable=False)
    is_verified_company = Column(Boolean, default=False, nullable=False)
    ats_platform = Column(String(50), nullable=True)
    company_reputation_score = Column(Float, default=0.5, nullable=False)
    discovered_at = Column(DateTime(timezone=True), nullable=True)
    skill_match_score = Column(Float, nullable=True)
    embedding = Column(Vector(1536), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)

    source = relationship("JobSource", back_populates="jobs", lazy="selectin")
    applications = relationship(
        "Application",
        back_populates="job",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    referrals = relationship(
        "Referral",
        back_populates="job",
        cascade="all, delete-orphan",
        foreign_keys="Referral.job_id",
        lazy="selectin",
    )

    __table_args__ = (
        Index("ix_jobs_title", "title"),
        Index("ix_jobs_company", "company"),
        Index("ix_jobs_posted_at", "posted_at"),
        Index("ix_jobs_external_id", "external_id"),
        Index("ix_jobs_source_name", "source_name"),
        Index("ix_jobs_search_keyword", "search_keyword"),
        Index("ix_jobs_search_location", "search_location"),
        Index("ix_jobs_job_country", "job_country"),
        Index("ix_jobs_job_city", "job_city"),
        Index("ix_jobs_is_india_focused", "is_india_focused"),
        Index("ix_jobs_is_internship", "is_internship"),
        Index("ix_jobs_is_fresher_friendly", "is_fresher_friendly"),
        Index("ix_jobs_is_verified_job", "is_verified_job"),
        Index("ix_jobs_is_india_job", "is_india_job"),
        Index("ix_jobs_is_verified_company", "is_verified_company"),
        Index("ix_jobs_ats_platform", "ats_platform"),
        Index("ix_jobs_experience_min", "experience_min"),
        Index("ix_jobs_experience_max", "experience_max"),
        Index("ix_jobs_salary_min_inr", "salary_min_inr"),
        Index("ix_jobs_salary_max_inr", "salary_max_inr"),
        Index("ix_jobs_discovered_at", "discovered_at"),
        Index("ix_jobs_skill_match_score", "skill_match_score"),
        Index("ix_jobs_company_reputation_score", "company_reputation_score"),
        Index(
            "ix_jobs_embedding_ivfflat",
            "embedding",
            postgresql_using="ivfflat",
            postgresql_with={"lists": 100},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_jobs_is_active", "is_active"),
        UniqueConstraint("source_id", "external_id", name="uq_jobs_source_external_id"),
    )

    # Compatibility accessors for legacy callsites.
    @property
    def company_name(self) -> str:
        return self.company

    @company_name.setter
    def company_name(self, value: str) -> None:
        self.company = value

    @property
    def job_embedding(self):
        return self.embedding

    @job_embedding.setter
    def job_embedding(self, value) -> None:
        self.embedding = value

    @property
    def posted_date(self):
        return self.posted_at

    @posted_date.setter
    def posted_date(self, value) -> None:
        self.posted_at = value

    @property
    def site_id(self):
        return self.source_id

    @site_id.setter
    def site_id(self, value) -> None:
        self.source_id = value

    def __repr__(self) -> str:
        return f"<Job(title={self.title}, company={self.company})>"
