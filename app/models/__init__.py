"""
SQLAlchemy base model with common fields.
"""
from app.models.base import Base, BaseModel


# Import all models
from app.models.user import User
from app.models.resume import Resume, ResumeSkill
from app.models.job import Job, JobSource
from app.models.application import Application
from app.models.referral import Referral
from app.models.agent import AgentRun

# Backward-compat alias for legacy imports.
JobSite = JobSource

__all__ = [
    "Base",
    "BaseModel",
    "User",
    "Resume",
    "ResumeSkill",
    "Job",
    "JobSource",
    "JobSite",
    "Application",
    "Referral",
    "AgentRun",
]
