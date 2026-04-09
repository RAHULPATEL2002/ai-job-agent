"""
Resume schemas for request/response.
"""

from datetime import datetime
from typing import List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ResumeSkillSchema(BaseModel):
    """Resume skill schema."""

    model_config = ConfigDict(from_attributes=True)

    skill_name: str = Field(..., min_length=1, max_length=255)
    skill_level: str = Field("intermediate", pattern="^(beginner|intermediate|expert)$")


class ResumeBase(BaseModel):
    """Base resume schema."""

    experience_years: int = Field(default=0, ge=0, le=60)


class ResumeCreate(ResumeBase):
    """Resume creation schema (file upload handling is in endpoint)."""


class ResumeResponse(ResumeBase):
    """Resume response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    file_name: str
    experience_years: int
    uploaded_at: datetime
    processing_status: Literal["processing", "completed", "failed"] = "processing"
    has_embedding: bool = False
    is_active: bool
    created_at: datetime
    updated_at: datetime
    skills: Optional[List[ResumeSkillSchema]] = None


class ResumeWithEmbedding(ResumeResponse):
    """Resume with embedding vector."""

    resume_embedding: Optional[List[float]] = None


class ResumeUpdate(BaseModel):
    """Resume update schema."""

    model_config = ConfigDict(from_attributes=True)

    experience_years: Optional[int] = None
    is_active: Optional[bool] = None


class ResumeUploadResponse(BaseModel):
    """Upload response for async embedding pipeline."""

    resume_id: UUID
    file_name: str
    processing_status: Literal["processing", "completed", "failed"]
    task_id: Optional[str] = None
    message: str


class ResumeMatchItem(BaseModel):
    """Single matched job payload after resume upload."""

    job_id: UUID
    title: str
    company: str
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    match_score: float = Field(..., ge=0.0, le=2.0)
    final_score: float = Field(..., ge=0.0, le=2.0)
    location: Optional[str] = None
    job_url: Optional[str] = None
    job_city: Optional[str] = None
    job_country: Optional[str] = None
    salary_min_inr: Optional[float] = None
    salary_max_inr: Optional[float] = None
    experience_min: Optional[float] = None
    experience_max: Optional[float] = None
    is_internship: bool = False
    is_fresher_friendly: bool = False
    is_verified_job: bool = False
    is_verified_company: bool = False
    is_india_job: bool = False
    ats_platform: Optional[str] = None


class ResumeMatchResponse(BaseModel):
    """Resume processing + match retrieval response."""

    resume_id: UUID
    processing_status: Literal["processing", "completed", "failed"]
    processing_error: Optional[str] = None
    matches: List[ResumeMatchItem] = Field(default_factory=list)
