"""
ATS detection helpers based on job URL and source metadata.
"""

from __future__ import annotations


class AutoApplyPlatformDetector:
    @staticmethod
    def detect_platform(job_url: str | None, source_name: str | None = None) -> str | None:
        value = f"{job_url or ''} {source_name or ''}".lower()
        if "greenhouse.io" in value:
            return "greenhouse"
        if "lever.co" in value:
            return "lever"
        if "myworkdayjobs.com" in value or "workday.com" in value:
            return "workday"
        if "ashbyhq.com" in value:
            return "ashby"
        if "smartrecruiters.com" in value:
            return "smartrecruiters"
        if "linkedin.com" in value:
            return "linkedin_easy_apply"
        if "naukri.com" in value:
            return "naukri"
        if "indeed.com" in value:
            return "indeed_india"
        if "internshala.com" in value:
            return "internshala"
        return None
