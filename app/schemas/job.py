"""
Job ingestion and semantic matching schemas.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class JobSourceResponse(BaseModel):
    """Job source response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    base_url: str
    is_active: bool
    created_at: datetime


class JobIngestRequest(BaseModel):
    """Raw job payload accepted by ingestion API."""

    source_name: str = Field(..., min_length=1, max_length=255)
    source_base_url: HttpUrl
    title: str = Field(..., min_length=1, max_length=500)
    company: str = Field(..., min_length=1, max_length=255)
    location: Optional[str] = Field(default=None, max_length=255)
    description: str = Field(..., min_length=20)
    job_url: HttpUrl
    external_id: Optional[str] = Field(default=None, max_length=255)
    employment_type: Optional[str] = Field(default=None, max_length=100)
    salary_range: Optional[str] = Field(default=None, max_length=255)
    salary_min_inr: Optional[float] = Field(default=None, ge=0.0)
    salary_max_inr: Optional[float] = Field(default=None, ge=0.0)
    posted_at: Optional[datetime] = None
    search_keyword: Optional[str] = Field(default=None, max_length=255)
    search_location: Optional[str] = Field(default=None, max_length=255)
    job_country: Optional[str] = Field(default=None, max_length=100)
    job_city: Optional[str] = Field(default=None, max_length=100)
    experience_min: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    experience_max: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    is_internship: bool = False
    is_fresher_friendly: bool = False
    is_verified_job: bool = False
    is_india_focused: bool = False
    is_india_job: bool = False
    is_verified_company: Optional[bool] = None
    ats_platform: Optional[str] = Field(default=None, max_length=50)
    company_reputation_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    discovered_at: Optional[datetime] = None
    skill_match_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class JobIngestBatchRequest(BaseModel):
    """Batch job ingestion payload."""

    jobs: list[JobIngestRequest] = Field(default_factory=list)


class JobResponse(BaseModel):
    """Job response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: UUID
    source_name: Optional[str] = None
    title: str
    company: str
    location: Optional[str] = None
    description: str
    job_url: str
    external_id: Optional[str] = None
    employment_type: Optional[str] = None
    salary_range: Optional[str] = None
    salary_min_inr: Optional[float] = None
    salary_max_inr: Optional[float] = None
    posted_at: Optional[datetime] = None
    search_keyword: Optional[str] = None
    search_location: Optional[str] = None
    job_country: Optional[str] = None
    job_city: Optional[str] = None
    experience_min: Optional[float] = None
    experience_max: Optional[float] = None
    is_internship: bool = False
    is_fresher_friendly: bool = False
    is_verified_job: bool = False
    is_india_focused: bool = False
    is_india_job: bool = False
    is_verified_company: Optional[bool] = None
    ats_platform: Optional[str] = None
    ats_supported: Optional[bool] = None
    company_reputation_score: Optional[float] = None
    discovered_at: Optional[datetime] = None
    skill_match_score: Optional[float] = None
    created_at: datetime
    updated_at: datetime
    similarity_score: Optional[float] = None
    final_score: Optional[float] = None
    embedding: Optional[list[float]] = None


class JobIngestResponse(BaseModel):
    """Ingestion operation result."""

    job: JobResponse
    created: bool


class JobMatchRequest(BaseModel):
    """Semantic job matching request."""

    resume_text: str = Field(..., min_length=2)
    limit: int = Field(default=10, ge=1, le=100)
    internship_mode: bool = False


class JobMatchItem(BaseModel):
    """Matched job result."""

    job: JobResponse
    similarity_score: float = Field(..., ge=0.0, le=1.0)


class JobMatchResponse(BaseModel):
    """Semantic match response."""

    matches: list[JobMatchItem]


class JobFindMatchesRequest(BaseModel):
    """Request schema for the AI Job Finder endpoint."""

    resume_text: str = Field(..., min_length=2)
    limit: int = Field(default=10, ge=1, le=100)
    internship_mode: bool = False


class JobFindMatchesItem(BaseModel):
    """Compact matched job payload for frontend rendering."""

    id: UUID
    title: str
    company: str
    location: Optional[str] = None
    apply_url: Optional[str] = None
    job_city: Optional[str] = None
    job_country: Optional[str] = None
    salary_min_inr: Optional[float] = None
    salary_max_inr: Optional[float] = None
    experience_min: Optional[float] = None
    experience_max: Optional[float] = None
    is_internship: bool = False
    is_fresher_friendly: bool = False
    is_verified_job: bool = False
    is_india_job: bool = False
    is_verified_company: bool = False
    ats_platform: Optional[str] = None
    ats_supported: Optional[bool] = None
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    match_score: float = Field(..., ge=0.0, le=2.0)
    final_score: float = Field(..., ge=0.0, le=2.0)
    embedding: Optional[list[float]] = None


class JobFindMatchesResponse(BaseModel):
    """Find-matches endpoint response."""

    jobs: list[JobFindMatchesItem]


class JobSourceIngestionResponse(BaseModel):
    """Response for source-based ingestion trigger."""

    status: str
    jobs_added: int
    fetched_total: int
    deduplicated_batch: int
    filtered_out: int = 0
    duplicates: int
    failed: int
    sources: dict[str, int]


class JobSearchResponse(BaseModel):
    """Paginated job list response for dashboard browsing."""

    total: int
    skip: int
    limit: int
    items: list[JobResponse]
