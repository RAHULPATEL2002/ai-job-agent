"""
Application tracking schemas.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ApplicationBase(BaseModel):
    """Base application schema."""
    notes: Optional[str] = None


class ApplicationCreate(BaseModel):
    """Application creation schema."""
    job_id: UUID
    resume_id: UUID


class ApplicationResponse(ApplicationBase):
    """Application response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    job_id: UUID
    resume_id: UUID
    match_score: float
    skill_match_score: float
    embedding_similarity: float
    experience_score: float
    location_score: float
    final_match_score: float
    status: str
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    job_location: Optional[str] = None
    salary_min_inr: Optional[float] = None
    salary_max_inr: Optional[float] = None
    is_verified_company: Optional[bool] = None
    is_india_job: Optional[bool] = None
    applied_at: Optional[datetime]
    submitted_at: Optional[datetime] = None
    confirmation_screenshot_path: Optional[str] = None
    error_message: Optional[str] = None
    ats_platform: Optional[str] = None
    auto_applied_at: Optional[datetime] = None
    tailored_summary: Optional[str] = None
    cover_letter: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ApplicationStatusUpdate(BaseModel):
    """Update application status."""
    status: str = Field(
        ...,
        pattern="^(queued|processing|submitted|failed|applied|auto_applied|viewed|interview|rejected|offer|accepted)$"
    )
    notes: Optional[str] = None


class ApplicationList(BaseModel):
    """Application list response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job_id: UUID
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    job_location: Optional[str] = None
    salary_min_inr: Optional[float] = None
    salary_max_inr: Optional[float] = None
    is_verified_company: Optional[bool] = None
    is_india_job: Optional[bool] = None
    status: str
    match_score: float
    final_match_score: float
    applied_at: Optional[datetime]
    submitted_at: Optional[datetime] = None
    confirmation_screenshot_path: Optional[str] = None
    error_message: Optional[str] = None
    ats_platform: Optional[str] = None
    auto_applied_at: Optional[datetime] = None
    created_at: datetime

