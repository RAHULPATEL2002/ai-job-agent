"""
India-focused external job source integrations.
"""

from app.services.job_sources.base import BaseJobSource, NormalizedJob
from app.services.job_sources.india_sources import (
    AshbyAtsSource,
    GreenhouseAtsSource,
    IndeedIndiaSource,
    InternshalaSource,
    LeverAtsSource,
    LinkedInIndiaSource,
    NaukriIndiaSource,
    SmartRecruitersSource,
    WorkdayAtsSource,
)


def get_job_sources() -> list[BaseJobSource]:
    """Return configured India-first job sources."""
    return [
        NaukriIndiaSource(),
        LinkedInIndiaSource(),
        IndeedIndiaSource(),
        InternshalaSource(),
        GreenhouseAtsSource(),
        LeverAtsSource(),
        WorkdayAtsSource(),
        SmartRecruitersSource(),
        AshbyAtsSource(),
    ]


__all__ = [
    "BaseJobSource",
    "NormalizedJob",
    "NaukriIndiaSource",
    "LinkedInIndiaSource",
    "IndeedIndiaSource",
    "InternshalaSource",
    "GreenhouseAtsSource",
    "LeverAtsSource",
    "WorkdayAtsSource",
    "SmartRecruitersSource",
    "AshbyAtsSource",
    "get_job_sources",
]
