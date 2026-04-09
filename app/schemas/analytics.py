"""
Analytics dashboard schemas.
"""

from pydantic import BaseModel


class JobStats(BaseModel):
    total_jobs_discovered: int


class ApplicationStats(BaseModel):
    total_applications: int
    auto_applied_count: int
    manual_applied_count: int


class MatchStats(BaseModel):
    average_match_score: float | None
    interview_rate: float | None
    response_rate: float | None
    advanced_analytics_enabled: bool


class ReferralStats(BaseModel):
    referral_conversion_rate: float | None
    advanced_analytics_enabled: bool


class AnalyticsDashboardResponse(BaseModel):
    job_stats: JobStats
    application_stats: ApplicationStats
    match_stats: MatchStats
    referral_stats: ReferralStats
