"""
India-first job intelligence utilities for ingestion, filtering, and ranking.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

from app.core.config import get_settings

settings = get_settings()


INDIA_CITIES: list[str] = [
    "Bengaluru",
    "Bangalore",
    "Hyderabad",
    "Pune",
    "Mumbai",
    "Delhi",
    "Delhi NCR",
    "Chennai",
    "Gurgaon",
    "Noida",
    "Kolkata",
    "Ahmedabad",
    "Jaipur",
    "Chandigarh",
]

INDIA_LOCATION_HINTS = {
    "india",
    "bharat",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "pune",
    "mumbai",
    "delhi",
    "ncr",
    "chennai",
    "gurgaon",
    "gurugram",
    "noida",
}

SPAM_URL_PATTERNS = (
    "jobz",
    "click.php",
    "trk=",
    "aff=",
    "referral=",
    "doubleclick",
    "adservice",
    "utm_source=spam",
)

UNKNOWN_COMPANY_MARKERS = {
    "",
    "n/a",
    "na",
    "unknown",
    "confidential",
    "not disclosed",
    "undisclosed",
}

ATS_HOST_PATTERNS = (
    "greenhouse.io",
    "jobs.lever.co",
    "myworkdayjobs.com",
    "ashbyhq.com",
    "smartrecruiters.com",
)


@dataclass(slots=True)
class LocationInfo:
    country: str | None
    city: str | None
    is_india_focused: bool


@dataclass(slots=True)
class ExperienceInfo:
    experience_min: float | None
    experience_max: float | None
    is_internship: bool
    is_fresher_friendly: bool


@dataclass(slots=True)
class QualityInfo:
    is_allowed: bool
    is_verified_job: bool
    reason: str | None = None


class IndiaJobIntelligence:
    """Rules and heuristics for India-focused job intelligence."""

    @staticmethod
    def parse_location(location: str | None, description: str | None = None) -> LocationInfo:
        text = " ".join(filter(None, [location, description])).strip()
        lowered = text.lower()

        city: str | None = None
        for item in INDIA_CITIES:
            if item.lower() in lowered:
                city = item
                break

        is_india = any(hint in lowered for hint in INDIA_LOCATION_HINTS)
        if not is_india and IndiaJobIntelligence.is_remote_hiring_india(location, description):
            is_india = True

        country = "India" if is_india else None
        return LocationInfo(country=country, city=city, is_india_focused=is_india)

    @staticmethod
    def is_remote_hiring_india(location: str | None, description: str | None) -> bool:
        loc = (location or "").lower()
        desc = (description or "").lower()
        remote_flag = "remote" in loc or "work from home" in loc or "remote" in desc
        india_hint = any(hint in desc for hint in INDIA_LOCATION_HINTS)
        return remote_flag and india_hint

    @staticmethod
    def classify_experience(title: str | None, description: str | None) -> ExperienceInfo:
        text = f"{title or ''} {description or ''}".lower()

        is_internship = any(
            token in text
            for token in (
                "internship",
                "intern ",
                "intern-",
                "trainee intern",
            )
        )
        fresher_terms = (
            "fresher",
            "0-1",
            "0-2",
            "0 to 1",
            "0 to 2",
            "entry level",
            "junior",
            "campus",
        )
        is_fresher_friendly = is_internship or any(token in text for token in fresher_terms)

        min_exp: float | None = None
        max_exp: float | None = None

        range_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:-|to)\s*(\d+(?:\.\d+)?)\s*(?:years|yrs|year|yr)",
            text,
        )
        if range_match:
            min_exp = float(range_match.group(1))
            max_exp = float(range_match.group(2))
        else:
            upto_match = re.search(r"(?:up to|upto)\s*(\d+(?:\.\d+)?)\s*(?:years|yrs|year|yr)", text)
            if upto_match:
                min_exp = 0.0
                max_exp = float(upto_match.group(1))
            else:
                at_least_match = re.search(
                    r"(?:minimum|min\.?)\s*(\d+(?:\.\d+)?)\s*(?:years|yrs|year|yr)",
                    text,
                )
                if at_least_match:
                    min_exp = float(at_least_match.group(1))
                    max_exp = None

        if is_internship:
            min_exp = 0.0 if min_exp is None else min(min_exp, 0.0)
            max_exp = 1.0 if max_exp is None else min(max_exp, 1.0)
        elif is_fresher_friendly and max_exp is None:
            max_exp = 2.0
            if min_exp is None:
                min_exp = 0.0

        return ExperienceInfo(
            experience_min=min_exp,
            experience_max=max_exp,
            is_internship=is_internship,
            is_fresher_friendly=is_fresher_friendly,
        )

    @staticmethod
    def normalize_salary_to_inr(salary_range: str | None) -> tuple[float | None, float | None]:
        if not salary_range:
            return None, None
        text = salary_range.lower()
        text = text.replace(",", " ")

        values = [float(match) for match in re.findall(r"\d+(?:\.\d+)?", text)]
        if not values:
            return None, None

        multiplier = 1.0
        if any(token in text for token in ("lpa", "lakh", "lakhs", "lac")):
            multiplier = 100000.0
        elif any(token in text for token in ("crore", "cr")):
            multiplier = 10000000.0
        elif any(token in text for token in ("usd", "$", "us$")):
            multiplier = float(getattr(settings, "USD_TO_INR_RATE", 83.0))
        elif "inr" in text or "rs" in text:
            multiplier = 1.0

        numeric = sorted(values)
        if len(numeric) == 1:
            return numeric[0] * multiplier, numeric[0] * multiplier
        return numeric[0] * multiplier, numeric[-1] * multiplier

    @staticmethod
    def evaluate_quality(
        *,
        job_url: str,
        company: str | None,
        description: str | None,
        posted_at: datetime | None,
        salary_range: str | None,
    ) -> QualityInfo:
        lowered_url = (job_url or "").lower()
        if any(pattern in lowered_url for pattern in SPAM_URL_PATTERNS):
            return QualityInfo(is_allowed=False, is_verified_job=False, reason="spam_url_pattern")

        if "redirect" in lowered_url or "/out?" in lowered_url or "url=" in lowered_url:
            return QualityInfo(is_allowed=False, is_verified_job=False, reason="suspicious_redirect")

        desc = (description or "").strip()
        if len(desc) < 80:
            return QualityInfo(is_allowed=False, is_verified_job=False, reason="missing_description")

        if posted_at is not None:
            now = datetime.now(timezone.utc)
            candidate = posted_at if posted_at.tzinfo else posted_at.replace(tzinfo=timezone.utc)
            max_age_days = max(7, int(getattr(settings, "JOB_QUALITY_MAX_AGE_DAYS", 120)))
            if candidate < now - timedelta(days=max_age_days):
                return QualityInfo(is_allowed=False, is_verified_job=False, reason="stale_job")

        company_norm = (company or "").strip().lower()
        if not salary_range and company_norm in UNKNOWN_COMPANY_MARKERS and len(desc) < 200:
            return QualityInfo(
                is_allowed=False,
                is_verified_job=False,
                reason="salary_and_company_unclear",
            )

        host = urlparse(job_url).netloc.lower()
        is_verified = bool(company_norm and company_norm not in UNKNOWN_COMPANY_MARKERS and len(desc) >= 150)
        if any(pattern in host for pattern in ATS_HOST_PATTERNS):
            is_verified = True

        return QualityInfo(is_allowed=True, is_verified_job=is_verified, reason=None)

    @staticmethod
    def company_reputation_score(company: str | None, job_url: str | None, is_verified_job: bool) -> float:
        company_name = (company or "").strip().lower()
        host = urlparse(job_url or "").netloc.lower()

        high_reputation_tokens = {
            "google",
            "microsoft",
            "amazon",
            "flipkart",
            "paytm",
            "zoho",
            "infosys",
            "tcs",
            "wipro",
            "hcl",
            "swiggy",
            "zomato",
            "razorpay",
        }
        if any(token in company_name for token in high_reputation_tokens):
            return 0.9
        if any(pattern in host for pattern in ATS_HOST_PATTERNS):
            return 0.75
        if is_verified_job:
            return 0.7
        return 0.45

    @staticmethod
    def is_india_allowed(location: str | None, description: str | None) -> bool:
        info = IndiaJobIntelligence.parse_location(location, description)
        return info.is_india_focused

    @staticmethod
    def city_boost_score(job_city: str | None, preferred_cities: list[str] | None) -> float:
        if not preferred_cities:
            return 0.5
        if not job_city:
            return 0.4
        normalized_city = job_city.strip().lower()
        normalized_preferences = {city.strip().lower() for city in preferred_cities if city.strip()}
        return 1.0 if normalized_city in normalized_preferences else 0.3

    @staticmethod
    def freshness_score(posted_at: datetime | None, discovered_at: datetime | None) -> float:
        reference = posted_at or discovered_at
        if reference is None:
            return 0.2
        candidate = reference if reference.tzinfo else reference.replace(tzinfo=timezone.utc)
        days_old = max(0.0, (datetime.now(timezone.utc) - candidate).total_seconds() / 86400.0)
        if days_old <= 2:
            return 1.0
        if days_old <= 7:
            return 0.8
        if days_old <= 14:
            return 0.6
        if days_old <= 30:
            return 0.4
        if days_old <= 45:
            return 0.2
        return 0.0

    @staticmethod
    def build_india_search_queries(keyword: str, city: str) -> list[str]:
        base = keyword.strip() or "Software Engineer"
        return [
            f"{base} {city}",
            f"Internship {city}",
            f"Fresher Developer {city}",
        ]
