"""
AI skill intelligence engine for enterprise-grade application scoring.
"""

from __future__ import annotations

import asyncio
import json
import math
import re

from openai import AsyncOpenAI
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.embedding_service import generate_embedding
from app.utils.parser import extract_skills

logger = get_logger(__name__)


class SkillProfile(BaseModel):
    """Structured representation extracted from resume/job text."""

    skills: list[str] = Field(default_factory=list)
    experience_years: float | None = None
    experience_level: str | None = None
    location: str | None = None
    remote_preference: bool | None = None


class MatchScoreBreakdown(BaseModel):
    """Detailed score output stored with applications."""

    skill_match_score: float
    embedding_similarity: float
    experience_score: float
    location_score: float
    final_match_score: float
    resume_skills: list[str] = Field(default_factory=list)
    job_skills: list[str] = Field(default_factory=list)


class AIMatchingEngine:
    """LLM + embedding backed scoring engine."""

    _MAX_LLM_RETRIES = 3

    def __init__(self) -> None:
        self.settings = get_settings()
        self._client = (
            AsyncOpenAI(api_key=self.settings.OPENAI_API_KEY)
            if self.settings.OPENAI_API_KEY
            else None
        )

    async def extract_resume_profile(self, resume_text: str) -> SkillProfile:
        """Extract structured resume profile."""
        return await self._extract_profile(resume_text, context="resume")

    async def extract_job_profile(self, job_description: str) -> SkillProfile:
        """Extract structured job profile."""
        return await self._extract_profile(job_description, context="job")

    async def score_resume_job(
        self,
        *,
        resume_text: str,
        job_description: str,
        resume_embedding: list[float] | None = None,
        job_embedding: list[float] | None = None,
        resume_experience_years: int | float | None = None,
        required_experience_level: str | None = None,
        preferred_location: str | None = None,
        job_location: str | None = None,
        remote_preference: bool | None = None,
        resume_profile: SkillProfile | None = None,
        job_profile: SkillProfile | None = None,
    ) -> MatchScoreBreakdown:
        """
        Produce weighted score:
          0.4 * embedding_similarity +
          0.3 * skill_overlap +
          0.2 * experience_match +
          0.1 * location_score
        """
        resume_profile = resume_profile or await self.extract_resume_profile(resume_text)
        job_profile = job_profile or await self.extract_job_profile(job_description)

        resume_skills = self._normalize_skills(resume_profile.skills)
        job_skills = self._normalize_skills(job_profile.skills)
        skill_overlap = self._skill_overlap_score(resume_skills, job_skills)

        embedding_similarity = await self._embedding_similarity(
            resume_text=resume_text,
            job_description=job_description,
            resume_embedding=resume_embedding,
            job_embedding=job_embedding,
        )

        experience_score = self._experience_match_score(
            resume_years=float(resume_experience_years)
            if resume_experience_years is not None
            else resume_profile.experience_years,
            job_required_years=job_profile.experience_years,
            resume_level=resume_profile.experience_level,
            required_level=required_experience_level or job_profile.experience_level,
        )

        location_score = self._location_score(
            preferred_location=preferred_location or resume_profile.location,
            job_location=job_location or job_profile.location,
            remote_preference=remote_preference
            if remote_preference is not None
            else resume_profile.remote_preference,
            job_remote_hint=job_profile.remote_preference,
        )

        final = self._clamp(
            0.4 * embedding_similarity
            + 0.3 * skill_overlap
            + 0.2 * experience_score
            + 0.1 * location_score
        )

        return MatchScoreBreakdown(
            skill_match_score=round(skill_overlap, 4),
            embedding_similarity=round(embedding_similarity, 4),
            experience_score=round(experience_score, 4),
            location_score=round(location_score, 4),
            final_match_score=round(final, 4),
            resume_skills=sorted(resume_skills),
            job_skills=sorted(job_skills),
        )

    async def _extract_profile(self, text: str, *, context: str) -> SkillProfile:
        cleaned = self._clean_text(text)
        fallback = self._extract_profile_fallback(cleaned, context=context)
        if not cleaned:
            return fallback

        llm_profile = await self._extract_profile_with_llm(cleaned, context=context)
        if llm_profile is None:
            return fallback
        return self._merge_profiles(primary=llm_profile, fallback=fallback)

    async def _extract_profile_with_llm(
        self,
        text: str,
        *,
        context: str,
    ) -> SkillProfile | None:
        if self._client is None:
            return None

        system_prompt = (
            "Extract structured hiring profile data.\n"
            "Return strict JSON with keys:\n"
            "skills: string[], experience_years: number|null, "
            "experience_level: string|null, location: string|null, "
            "remote_preference: boolean|null.\n"
            "Use only explicitly supported values."
        )
        user_prompt = (
            f"Context: {context}\n"
            f"Max skills: {self.settings.AI_MATCHING_MAX_SKILLS}\n"
            "Input text:\n"
            f"{text[:7000]}"
        )

        for attempt in range(1, self._MAX_LLM_RETRIES + 1):
            try:
                response = await self._client.chat.completions.create(
                    model=self.settings.AI_MATCHING_SKILLS_MODEL,
                    response_format={"type": "json_object"},
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=0.0,
                )
                raw = response.choices[0].message.content or "{}"
                parsed = json.loads(raw)
                profile = SkillProfile.model_validate(parsed)
                profile.skills = sorted(self._normalize_skills(profile.skills))
                profile.experience_level = self._normalize_experience_level(
                    profile.experience_level
                )
                profile.location = self._normalize_text(profile.location)
                return profile
            except (json.JSONDecodeError, ValidationError) as exc:
                logger.warning(
                    "ai_matching_profile_parse_failed context=%s attempt=%s error=%s",
                    context,
                    attempt,
                    exc,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "ai_matching_profile_llm_failed context=%s attempt=%s error=%s",
                    context,
                    attempt,
                    exc,
                )
            await asyncio.sleep(0.25 * attempt)

        return None

    def _extract_profile_fallback(self, text: str, *, context: str) -> SkillProfile:
        skills = sorted(self._normalize_skills(extract_skills(text)))
        years = self._extract_experience_years(text)
        level = self._extract_experience_level(text)
        location = self._extract_location(text)
        remote_preference = self._extract_remote_preference(text, context=context)
        return SkillProfile(
            skills=skills,
            experience_years=years,
            experience_level=level,
            location=location,
            remote_preference=remote_preference,
        )

    def _merge_profiles(self, *, primary: SkillProfile, fallback: SkillProfile) -> SkillProfile:
        merged_skills = sorted(set(primary.skills).union(fallback.skills))
        return SkillProfile(
            skills=merged_skills,
            experience_years=primary.experience_years
            if primary.experience_years is not None
            else fallback.experience_years,
            experience_level=primary.experience_level or fallback.experience_level,
            location=primary.location or fallback.location,
            remote_preference=primary.remote_preference
            if primary.remote_preference is not None
            else fallback.remote_preference,
        )

    async def _embedding_similarity(
        self,
        *,
        resume_text: str,
        job_description: str,
        resume_embedding: list[float] | None,
        job_embedding: list[float] | None,
    ) -> float:
        resume_vector = resume_embedding or await generate_embedding(resume_text)
        job_vector = job_embedding or await generate_embedding(job_description)
        similarity = self._cosine_similarity(resume_vector, job_vector)
        # Clamp cosine from [-1, 1] into [0, 1].
        return self._clamp((similarity + 1.0) / 2.0)

    def _skill_overlap_score(self, resume_skills: set[str], job_skills: set[str]) -> float:
        if not job_skills or not resume_skills:
            return 0.0
        overlap = len(resume_skills.intersection(job_skills))
        return self._clamp(overlap / max(len(job_skills), 1))

    def _experience_match_score(
        self,
        *,
        resume_years: float | None,
        job_required_years: float | None,
        resume_level: str | None,
        required_level: str | None,
    ) -> float:
        if resume_years is None and resume_level is None:
            return 0.0

        years_score = 0.8
        if job_required_years is not None and job_required_years > 0:
            if resume_years is None:
                years_score = 0.4
            else:
                years_score = self._clamp(resume_years / job_required_years)
        elif resume_years is not None:
            years_score = 1.0

        level_score = 0.8
        normalized_resume_level = self._normalize_experience_level(resume_level)
        normalized_required_level = self._normalize_experience_level(required_level)
        if normalized_required_level is not None:
            if normalized_resume_level is None:
                level_score = 0.5
            else:
                scale = {"entry": 1, "mid": 2, "senior": 3}
                diff = abs(
                    scale[normalized_resume_level] - scale[normalized_required_level]
                )
                level_score = self._clamp(1.0 - (diff / 2.0))
        elif normalized_resume_level is not None:
            level_score = 1.0

        return self._clamp(0.6 * years_score + 0.4 * level_score)

    def _location_score(
        self,
        *,
        preferred_location: str | None,
        job_location: str | None,
        remote_preference: bool | None,
        job_remote_hint: bool | None,
    ) -> float:
        normalized_job_location = self._normalize_text(job_location)
        normalized_preferred_location = self._normalize_text(preferred_location)
        job_is_remote = bool(job_remote_hint) or (
            normalized_job_location is not None
            and "remote" in normalized_job_location.lower()
        )

        if job_is_remote:
            score = 1.0
        elif normalized_job_location and normalized_preferred_location:
            score = (
                1.0
                if self._locations_compatible(
                    normalized_preferred_location,
                    normalized_job_location,
                )
                else 0.35
            )
        else:
            score = 0.6

        if remote_preference is True and not job_is_remote:
            score = min(score, 0.5)
        if remote_preference is False and job_is_remote:
            score = min(score, 0.7)
        return self._clamp(score)

    @staticmethod
    def _locations_compatible(preferred: str, job_location: str) -> bool:
        preferred_lower = preferred.lower()
        job_lower = job_location.lower()
        return preferred_lower in job_lower or job_lower in preferred_lower

    @staticmethod
    def _extract_experience_years(text: str) -> float | None:
        match = re.search(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years|yrs)\b", text, flags=re.I)
        if not match:
            return None
        return float(match.group(1))

    @staticmethod
    def _extract_experience_level(text: str) -> str | None:
        lowered = text.lower()
        if any(keyword in lowered for keyword in ("senior", "lead", "staff", "principal")):
            return "senior"
        if any(keyword in lowered for keyword in ("mid-level", "mid level", "intermediate")):
            return "mid"
        if any(keyword in lowered for keyword in ("entry", "junior", "fresher", "intern")):
            return "entry"
        years = AIMatchingEngine._extract_experience_years(text)
        if years is None:
            return None
        if years >= 5:
            return "senior"
        if years >= 2:
            return "mid"
        return "entry"

    @staticmethod
    def _extract_location(text: str) -> str | None:
        match = re.search(
            r"(?:location|based in|located in)\s*[:\-]\s*([A-Za-z0-9, .\-]{2,80})",
            text,
            flags=re.I,
        )
        if match:
            return AIMatchingEngine._normalize_text(match.group(1))
        if "remote" in text.lower():
            return "Remote"
        return None

    @staticmethod
    def _extract_remote_preference(text: str, *, context: str) -> bool | None:
        lowered = text.lower()
        if "remote" in lowered:
            return True
        if context == "job" and any(word in lowered for word in ("on-site", "onsite")):
            return False
        return None

    @staticmethod
    def _normalize_experience_level(level: str | None) -> str | None:
        if not level:
            return None
        lowered = level.strip().lower()
        mapping = {
            "entry": "entry",
            "junior": "entry",
            "fresher": "entry",
            "intern": "entry",
            "mid": "mid",
            "mid-level": "mid",
            "intermediate": "mid",
            "senior": "senior",
            "lead": "senior",
            "staff": "senior",
            "principal": "senior",
        }
        return mapping.get(lowered, lowered if lowered in {"entry", "mid", "senior"} else None)

    @staticmethod
    def _normalize_text(value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split()).strip()
        return cleaned if cleaned else None

    @staticmethod
    def _clean_text(value: str | None) -> str:
        if not value:
            return ""
        return " ".join(value.split())

    @staticmethod
    def _normalize_skills(skills: list[str]) -> set[str]:
        normalized: set[str] = set()
        for skill in skills:
            cleaned = " ".join(skill.lower().split()).strip()
            if cleaned:
                normalized.add(cleaned)
        return normalized

    @staticmethod
    def _clamp(value: float, minimum: float = 0.0, maximum: float = 1.0) -> float:
        return max(minimum, min(maximum, value))

    @staticmethod
    def _cosine_similarity(first: list[float], second: list[float]) -> float:
        if not first or not second:
            return 0.0
        if len(first) != len(second):
            min_dim = min(len(first), len(second))
            first = first[:min_dim]
            second = second[:min_dim]
        numerator = sum(a * b for a, b in zip(first, second))
        first_norm = math.sqrt(sum(a * a for a in first))
        second_norm = math.sqrt(sum(b * b for b in second))
        if first_norm == 0 or second_norm == 0:
            return 0.0
        return numerator / (first_norm * second_norm)
