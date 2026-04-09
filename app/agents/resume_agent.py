"""
Resume analysis agent: Extract insights and skills from resume.
"""

from __future__ import annotations

import logging
import re
from typing import Any
from uuid import UUID

from app.utils.parser import extract_skills

logger = logging.getLogger(__name__)


class ResumeAnalysisAgent:
    """Autonomous agent for resume analysis."""

    @staticmethod
    def _experience_level(resume_text: str) -> str:
        text = resume_text.lower()
        if any(token in text for token in ("principal", "staff engineer", "architect", "lead engineer")):
            return "senior"
        if any(token in text for token in ("senior", "5+ years", "6+ years", "7+ years", "8+ years")):
            return "senior"
        if any(token in text for token in ("intern", "fresher", "entry level", "0-1 years", "0-2 years")):
            return "entry"
        return "mid"

    @staticmethod
    def _recommendations(resume_text: str, skills: list[str]) -> list[str]:
        suggestions: list[str] = []
        text = resume_text.lower()
        if "project" not in text:
            suggestions.append("Add 2-3 production projects with measurable outcomes.")
        if "%" not in resume_text and "increased" not in text and "reduced" not in text:
            suggestions.append("Quantify impact (latency reduction, cost savings, conversion lift).")
        if "github.com" not in text:
            suggestions.append("Add GitHub links for your strongest code samples.")
        if not any(skill in {"docker", "kubernetes", "aws", "gcp", "azure"} for skill in skills):
            suggestions.append("Add at least one cloud/devops skill for better shortlist rates.")
        if not any(skill in {"sql", "postgresql", "mysql", "mongodb"} for skill in skills):
            suggestions.append("Add database experience and one relevant project.")
        if len(suggestions) < 3:
            suggestions.append("Tailor summary for target role (Backend/ML/Data) with role-specific keywords.")
        return suggestions[:6]

    @staticmethod
    def _score_resume(cleaned_text: str, skills: list[str], recommendations: list[str]) -> int:
        score = 40
        word_count = len(cleaned_text.split())
        score += min(20, max(0, (word_count - 120) // 15))
        score += min(20, len(skills) * 2)
        has_github = "github.com" in cleaned_text.lower()
        has_numbers = any(ch.isdigit() for ch in cleaned_text)
        if has_github:
            score += 8
        if has_numbers:
            score += 6
        score -= min(20, len(recommendations) * 3)
        return int(max(0, min(100, score)))

    async def analyze(self, resume_text: str, user_id: UUID) -> dict[str, Any]:
        """Analyze resume with deterministic scoring and recommendations."""
        try:
            logger.info("resume_analysis_started user_id=%s", user_id)
            cleaned = " ".join((resume_text or "").split()).strip()
            skills = sorted(set(extract_skills(cleaned)))
            experience_level = self._experience_level(cleaned)
            certifications = sorted(
                set(
                    match.group(0)
                    for match in re.finditer(
                        r"(aws|gcp|azure|oracle|scrum|pmp|kubernetes|cka|ckad)[^\n,;:.]*cert",
                        cleaned.lower(),
                    )
                )
            )
            strengths = []
            if len(skills) >= 8:
                strengths.append("Strong technical breadth")
            if any(token in cleaned.lower() for token in ("internship", "applied", "deployed", "production")):
                strengths.append("Hands-on execution experience")
            if any(token in cleaned.lower() for token in ("team", "collaborat", "stakeholder")):
                strengths.append("Collaboration and communication signals")

            analysis: dict[str, Any] = {
                "skills": skills,
                "experience_level": experience_level,
                "industries": [],
                "certifications": certifications,
                "strengths": strengths,
                "recommendations": self._recommendations(cleaned, skills),
                "summary_metrics": {
                    "word_count": len(cleaned.split()),
                    "skill_count": len(skills),
                    "has_github": "github.com" in cleaned.lower(),
                    "has_quantified_impact": "%" in cleaned or "improved" in cleaned.lower(),
                },
            }
            analysis["resume_score"] = self._score_resume(
                cleaned,
                skills,
                analysis["recommendations"],
            )

            logger.info(
                "resume_analysis_completed user_id=%s skills=%s recommendations=%s",
                user_id,
                len(skills),
                len(analysis["recommendations"]),
            )
            return analysis

        except Exception as e:
            logger.error("resume_analysis_error user_id=%s error=%s", user_id, e)
            raise
