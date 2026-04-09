"""
Pydantic schemas for API validation.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserBase(BaseModel):
    """Base user schema."""
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr


class UserCreate(UserBase):
    """User creation schema."""
    password: str = Field(..., min_length=8, max_length=255)


class UserLogin(BaseModel):
    """User login schema."""
    email: EmailStr
    password: str


class UserResponse(UserBase):
    """User response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_active: bool
    is_verified: bool
    preferred_country: str
    preferred_cities: list[str]
    internship_only: bool
    is_fresher: bool
    is_student: bool
    total_experience_years: int
    expected_salary_inr: Optional[int]
    preferred_work_mode: str
    subscription_plan: str
    discovery_quota_used: int
    auto_apply_quota_used: int
    quota_reset_date: datetime
    created_at: datetime
    updated_at: datetime


class UserUpdate(BaseModel):
    """User update schema."""

    model_config = ConfigDict(from_attributes=True)

    name: Optional[str] = None
    email: Optional[EmailStr] = None
    preferred_country: Optional[str] = None
    preferred_cities: Optional[list[str]] = None
    internship_only: Optional[bool] = None
    is_fresher: Optional[bool] = None
    is_student: Optional[bool] = None
    total_experience_years: Optional[int] = Field(default=None, ge=0, le=50)
    expected_salary_inr: Optional[int] = Field(default=None, ge=0)
    preferred_work_mode: Optional[str] = Field(default=None, pattern="^(remote|hybrid|onsite)$")


class AuthResponse(BaseModel):
    """Authentication response payload."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse
