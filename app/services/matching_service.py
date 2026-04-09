"""
Lightweight skill matching service used by discovery and automation flows.
"""

from __future__ import annotations

from app.utils.parser import extract_skills


class MatchingService:
    """Skill-overlap based scoring utility."""

    @staticmethod
    def calculate_skill_match_score(resume_text: str, job_description: str) -> float:
        """
        Calculate a normalized skill-match score [0, 1].
        Uses deterministic overlap between extracted resume and job skills.
        """
        resume_skills = set(extract_skills(resume_text or ""))
        job_skills = set(extract_skills(job_description or ""))

        if not job_skills:
            return 0.0
        if not resume_skills:
            return 0.0

        overlap = resume_skills.intersection(job_skills)
        return max(0.0, min(1.0, len(overlap) / len(job_skills)))
