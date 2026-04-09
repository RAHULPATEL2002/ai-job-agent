"""
Backward-compatible wrapper for job matching service.
"""

from app.services.job_matching_service import JobMatchingService


class JobMatchService(JobMatchingService):
    """Legacy alias for compatibility."""
