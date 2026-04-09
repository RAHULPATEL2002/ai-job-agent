"""
ATS-specific automation handlers.
"""

from app.automation.handlers.base_handler import ApplyMode, ApplicationResult, CandidateProfile
from app.automation.handlers.greenhouse_handler import GreenhouseHandler
from app.automation.handlers.lever_handler import LeverHandler
from app.automation.handlers.linkedin_handler import LinkedInHandler
from app.automation.handlers.naukri_handler import NaukriHandler
from app.automation.handlers.ashby_handler import AshbyHandler
from app.automation.handlers.smartrecruiters_handler import SmartRecruitersHandler
from app.automation.handlers.workday_handler import WorkdayHandler

__all__ = [
    "ApplyMode",
    "ApplicationResult",
    "CandidateProfile",
    "GreenhouseHandler",
    "LeverHandler",
    "WorkdayHandler",
    "LinkedInHandler",
    "NaukriHandler",
    "AshbyHandler",
    "SmartRecruitersHandler",
]
