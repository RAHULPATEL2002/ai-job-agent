"""
Production job ingestion service with real external sources and India-first filtering.
"""

from __future__ import annotations

import asyncio
import email.utils
import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable
from urllib.parse import urlparse, urlsplit, urlunsplit
from uuid import UUID

import httpx
from sqlalchemy import and_, func, literal, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.automation.ats_detector import AutoApplyPlatformDetector
from app.core.config import get_settings
from app.models import Job, JobSource
from app.schemas.job import JobIngestRequest
from app.services.embedding_service import generate_embedding
from app.services.india_job_intelligence import IndiaJobIntelligence

logger = logging.getLogger(__name__)
settings = get_settings()


class JobIngestionService:
    """Handles external ingestion lifecycle: fetch, normalize, dedupe, embed, store."""

    SOURCE_ADZUNA = "Adzuna"
    SOURCE_JSEARCH = "JSearch"
    SOURCE_ARBEITNOW = "Arbeitnow"
    SOURCE_REMOTIVE = "Remotive"
    SOURCE_INTERNSHALA_RSS = "Internshala RSS"
    SOURCE_INTERNSHALA_SEARCH = "Internshala Search"
    SOURCE_INTERNSHALA_JOBS_SEARCH = "Internshala Jobs Search"
    SOURCE_SERPAPI_GOOGLE_JOBS = "SerpAPI Google Jobs"
    DISALLOWED_LEGACY_SOURCES = {"RemoteOK"}

    @staticmethod
    def _normalize_text(text: str | None) -> str | None:
        if text is None:
            return None
        cleaned = " ".join(str(text).split()).strip()
        return cleaned or None

    @staticmethod
    def _normalize_url(url: str) -> str:
        parsed = urlsplit(url.strip())
        query_params: list[str] = []
        for part in parsed.query.split("&"):
            if not part:
                continue
            key = part.split("=", 1)[0].lower()
            if key.startswith("utm_") or key in {"trk", "ref", "source", "session"}:
                continue
            query_params.append(part)
        rebuilt = urlunsplit(
            (
                parsed.scheme.lower(),
                parsed.netloc.lower(),
                parsed.path.rstrip("/"),
                "&".join(query_params),
                "",
            )
        )
        return rebuilt

    @staticmethod
    def _normalize_external_id(value: str | None) -> str | None:
        cleaned = JobIngestionService._normalize_text(value)
        return cleaned if cleaned else None

    @staticmethod
    def _normalize_posted_at(value: datetime | None) -> datetime:
        if value is None:
            return datetime.now(timezone.utc).replace(tzinfo=None)
        if value.tzinfo is None:
            return value
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _normalize_tz_aware(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @staticmethod
    def _parse_datetime(value: Any) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            if value.tzinfo is None:
                return value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc)
        candidate = str(value).strip()
        if not candidate:
            return None

        iso_candidate = candidate.replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(iso_candidate)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed.astimezone(timezone.utc)
        except ValueError:
            pass

        try:
            parsed_feed = email.utils.parsedate_to_datetime(candidate)
            if parsed_feed is None:
                return None
            if parsed_feed.tzinfo is None:
                return parsed_feed.replace(tzinfo=timezone.utc)
            return parsed_feed.astimezone(timezone.utc)
        except Exception:  # noqa: BLE001
            return None

    @staticmethod
    def _parse_relative_posted_text(value: str | None) -> datetime | None:
        if not value:
            return None
        lowered = value.strip().lower()
        match = re.search(r"(\d+)\s+(hour|day|week|month|year)", lowered)
        if not match:
            return None
        amount = int(match.group(1))
        unit = match.group(2)
        now = datetime.now(timezone.utc)
        if unit == "hour":
            return (now - timedelta(hours=amount)).replace(tzinfo=None)
        if unit == "day":
            return (now - timedelta(days=amount)).replace(tzinfo=None)
        if unit == "week":
            return (now - timedelta(weeks=amount)).replace(tzinfo=None)
        if unit == "month":
            return (now - timedelta(days=30 * amount)).replace(tzinfo=None)
        if unit == "year":
            return (now - timedelta(days=365 * amount)).replace(tzinfo=None)
        return None

    @staticmethod
    def _normalize_embedding_dimension(vector: list[float]) -> list[float]:
        expected = settings.EMBEDDING_DIMENSION
        if len(vector) == expected:
            return vector
        if len(vector) > expected:
            logger.warning(
                "job_embedding_dimension_truncated expected=%s actual=%s",
                expected,
                len(vector),
            )
            return vector[:expected]
        logger.warning(
            "job_embedding_dimension_padded expected=%s actual=%s",
            expected,
            len(vector),
        )
        return vector + [0.0] * (expected - len(vector))

    @staticmethod
    def _base_url_from_job_url(job_url: str) -> str:
        parsed = urlsplit(job_url)
        return f"{parsed.scheme}://{parsed.netloc}"

    @staticmethod
    def _bool_value(value: Any, *, default: bool = False) -> bool:
        if value is None:
            return default
        if isinstance(value, bool):
            return value
        raw = str(value).strip().lower()
        if raw in {"1", "true", "yes", "y"}:
            return True
        if raw in {"0", "false", "no", "n"}:
            return False
        return default

    @staticmethod
    def _job_signature(title: str, company: str, location: str | None) -> tuple[str, str, str]:
        return (
            title.strip().casefold(),
            company.strip().casefold(),
            (location or "").strip().casefold(),
        )

    @staticmethod
    def _is_cse_relevant_role(title: str | None, description: str | None) -> bool:
        combined = " ".join(filter(None, [title, description])).lower()
        if not combined:
            return False
        cse_tokens = (
            "software",
            "developer",
            "engineer",
            "backend",
            "frontend",
            "full stack",
            "fullstack",
            "python",
            "java",
            "react",
            "node",
            "data",
            "machine learning",
            "ml",
            "ai",
            "cloud",
            "devops",
            "qa",
            "sre",
            "intern",
            "fresher",
            "analyst",
        )
        return any(token in combined for token in cse_tokens)

    @staticmethod
    def _is_india_eligible(raw_job: dict[str, Any]) -> bool:
        source_name = (raw_job.get("source") or "").strip().lower()
        source_base_url = (raw_job.get("source_base_url") or "").strip().lower()
        job_country = (raw_job.get("job_country") or "").strip().lower()
        location = (raw_job.get("location") or "").strip().lower()
        description = (raw_job.get("description") or "").strip().lower()
        title = (raw_job.get("title") or "").strip().lower()
        hiring_locations = (raw_job.get("hiring_locations") or "").strip().lower()
        remote_allowed = JobIngestionService._bool_value(
            raw_job.get("remote_allowed"),
            default=False,
        )

        trusted_source_tokens = {
            "internshala",
            "naukri",
            "indeed india",
            "linkedin india",
            "jsearch",
            "adzuna",
            "serpapi",
            "greenhouse",
            "lever",
            "workday",
            "ashby",
            "smartrecruiters",
        }
        source_is_trusted = any(token in source_name for token in trusted_source_tokens)
        cse_relevant = JobIngestionService._is_cse_relevant_role(title, description)

        if source_is_trusted:
            if source_name.startswith("internshala") or "india" in source_name:
                return True
            # Graceful fallback: keep unknown-location technical jobs from trusted sources.
            if cse_relevant and (not location or job_country in {"", "india"}):
                return True

        if ".in" in source_base_url or "india" in source_base_url:
            if location in {"", "remote", "remote (india)"} or "india" in location:
                return True

        if job_country == "india":
            return True
        if "india" in location:
            return True
        allowed_markers = [entry.strip().lower() for entry in settings.INDIA_ALLOWED_LOCATIONS]
        if any(marker in location for marker in allowed_markers):
            return True
        if remote_allowed:
            combined = f"{hiring_locations} {description} {location}"
            if "india" in combined or any(marker in combined for marker in allowed_markers):
                return True
        # Keep unknown-location jobs from India-first sources for downstream filtering.
        if not location and (source_is_trusted or ".in" in source_base_url or "india" in source_base_url):
            return True

        # Graceful fallback for technical roles from trusted sources (location metadata is often incomplete).
        if cse_relevant and source_is_trusted:
            return True
        return False

    @staticmethod
    def _safe_salary_range(
        min_salary: Any,
        max_salary: Any,
        currency: str | None = None,
    ) -> str | None:
        try:
            min_value = float(min_salary) if min_salary is not None else None
        except (TypeError, ValueError):
            min_value = None
        try:
            max_value = float(max_salary) if max_salary is not None else None
        except (TypeError, ValueError):
            max_value = None

        if min_value is None and max_value is None:
            return None
        prefix = (currency or "").upper().strip()
        if prefix:
            prefix = f"{prefix} "
        if min_value is not None and max_value is not None:
            return f"{prefix}{min_value:g} - {max_value:g}"
        if min_value is not None:
            return f"{prefix}{min_value:g}+"
        return f"{prefix}up to {max_value:g}"

    @staticmethod
    async def _http_json(
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=35.0, follow_redirects=True) as client:
            response = await client.get(url, headers=headers, params=params)
            response.raise_for_status()
            return response.json()

    @staticmethod
    async def _http_text(url: str, *, headers: dict[str, str] | None = None) -> str:
        async with httpx.AsyncClient(timeout=35.0, follow_redirects=True) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            return response.text

    @staticmethod
    async def _fetch_adzuna_jobs() -> list[dict[str, Any]]:
        app_id = (settings.ADZUNA_APP_ID or "").strip()
        app_key = (settings.ADZUNA_APP_KEY or "").strip()
        if not app_id or not app_key:
            logger.info("adzuna_ingestion_skipped_missing_credentials")
            return []

        jobs: list[dict[str, Any]] = []
        base_url = f"https://api.adzuna.com/v1/api/jobs/{settings.ADZUNA_COUNTRY}/search"
        query_terms = [entry.strip() for entry in settings.SERPAPI_QUERY_TERMS if entry.strip()]
        if not query_terms:
            query_terms = ["software engineer", "machine learning engineer", "internship"]
        cities = [entry.strip() for entry in settings.SERPAPI_CITIES if entry.strip()]
        if not cities:
            cities = ["India"]
        for city in cities:
            for query_term in query_terms:
                for page in range(1, max(1, settings.ADZUNA_MAX_PAGES) + 1):
                    params = {
                        "app_id": app_id,
                        "app_key": app_key,
                        "results_per_page": settings.ADZUNA_RESULTS_PER_PAGE,
                        "where": city,
                        "what": query_term,
                        "sort_by": "date",
                    }
                    try:
                        payload = await JobIngestionService._http_json(
                            f"{base_url}/{page}",
                            params=params,
                        )
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(
                            "adzuna_fetch_failed city=%s query=%s page=%s error=%s",
                            city,
                            query_term,
                            page,
                            exc,
                        )
                        continue

                    for item in payload.get("results", []):
                        title = JobIngestionService._normalize_text(item.get("title"))
                        company = JobIngestionService._normalize_text(
                            (item.get("company") or {}).get("display_name")
                        )
                        description = JobIngestionService._normalize_text(item.get("description"))
                        job_url = JobIngestionService._normalize_text(item.get("redirect_url"))
                        location = JobIngestionService._normalize_text(
                            (item.get("location") or {}).get("display_name")
                        )
                        if not title or not company or not description or not job_url:
                            continue

                        jobs.append(
                            {
                                "title": title,
                                "company": company,
                                "description": description,
                                "location": location,
                                "job_country": "India",
                                "employment_type": JobIngestionService._normalize_text(
                                    item.get("contract_time") or item.get("contract_type")
                                ),
                                "salary_range": JobIngestionService._safe_salary_range(
                                    item.get("salary_min"),
                                    item.get("salary_max"),
                                    "INR",
                                ),
                                "salary_min_inr": item.get("salary_min"),
                                "salary_max_inr": item.get("salary_max"),
                                "source": JobIngestionService.SOURCE_ADZUNA,
                                "source_base_url": "https://www.adzuna.in",
                                "job_url": job_url,
                                "external_id": str(item.get("id")) if item.get("id") else None,
                                "posted_at": JobIngestionService._parse_datetime(item.get("created")),
                                "search_keyword": query_term,
                                "search_location": city,
                                "remote_allowed": False,
                            }
                        )
        logger.info("adzuna_jobs_fetched count=%s", len(jobs))
        return jobs

    @staticmethod
    async def _fetch_jsearch_jobs() -> list[dict[str, Any]]:
        rapidapi_key = (settings.RAPIDAPI_KEY or "").strip()
        if not rapidapi_key:
            logger.info("jsearch_ingestion_skipped_missing_rapidapi_key")
            return []

        host = settings.RAPIDAPI_JSEARCH_HOST
        url = f"https://{host}/search"
        headers = {
            "X-RapidAPI-Key": rapidapi_key,
            "X-RapidAPI-Host": host,
        }
        base_terms = [entry.strip() for entry in settings.SERPAPI_QUERY_TERMS if entry.strip()]
        if not base_terms:
            base_terms = [
                "software engineer",
                "machine learning engineer",
                "data analyst",
                "internship software",
                "fresher developer",
            ]
        cities = [entry.strip() for entry in settings.SERPAPI_CITIES if entry.strip()]
        if not cities:
            cities = ["India"]
        query_terms = [f"{term} jobs in {city} India" for city in cities for term in base_terms]
        jobs: list[dict[str, Any]] = []
        for term in query_terms:
            params = {
                "query": term,
                "page": "1",
                "num_pages": str(max(1, settings.RAPIDAPI_JSEARCH_MAX_PAGES)),
            }
            try:
                payload = await JobIngestionService._http_json(url, headers=headers, params=params)
            except Exception as exc:  # noqa: BLE001
                logger.warning("jsearch_fetch_failed query=%s error=%s", term, exc)
                continue

            for item in payload.get("data", []):
                title = JobIngestionService._normalize_text(item.get("job_title"))
                company = JobIngestionService._normalize_text(item.get("employer_name"))
                description = JobIngestionService._normalize_text(item.get("job_description"))
                job_url = JobIngestionService._normalize_text(
                    item.get("job_apply_link") or item.get("job_google_link")
                )
                if not title or not company or not description or not job_url:
                    continue

                location_parts = [
                    JobIngestionService._normalize_text(item.get("job_city")),
                    JobIngestionService._normalize_text(item.get("job_state")),
                    JobIngestionService._normalize_text(item.get("job_country")),
                ]
                location = ", ".join([part for part in location_parts if part]) or None
                remote_allowed = JobIngestionService._bool_value(item.get("job_is_remote"), default=False)
                salary_currency = JobIngestionService._normalize_text(item.get("job_salary_currency"))
                salary_min = item.get("job_min_salary")
                salary_max = item.get("job_max_salary")
                salary_range = JobIngestionService._safe_salary_range(
                    salary_min,
                    salary_max,
                    salary_currency,
                )

                jobs.append(
                    {
                        "title": title,
                        "company": company,
                        "description": description,
                        "location": location,
                        "job_country": JobIngestionService._normalize_text(item.get("job_country")),
                        "employment_type": JobIngestionService._normalize_text(
                            item.get("job_employment_type")
                        ),
                        "salary_range": salary_range,
                        "source": JobIngestionService.SOURCE_JSEARCH,
                        "source_base_url": "https://rapidapi.com",
                        "job_url": job_url,
                        "external_id": JobIngestionService._normalize_text(item.get("job_id")),
                        "posted_at": JobIngestionService._parse_datetime(
                            item.get("job_posted_at_datetime_utc")
                        ),
                        "search_keyword": term,
                        "search_location": "India",
                        "remote_allowed": remote_allowed,
                        "hiring_locations": JobIngestionService._normalize_text(
                            item.get("job_country")
                        ),
                    }
                )
        logger.info("jsearch_jobs_fetched count=%s", len(jobs))
        return jobs

    @staticmethod
    async def _fetch_serpapi_google_jobs() -> list[dict[str, Any]]:
        api_key = (settings.SERPAPI_API_KEY or "").strip()
        if not api_key:
            logger.info("serpapi_google_jobs_skipped_missing_api_key")
            return []

        base_url = "https://serpapi.com/search.json"
        max_pages = max(1, int(settings.SERPAPI_MAX_PAGES))
        queries = [entry.strip() for entry in settings.SERPAPI_QUERY_TERMS if entry.strip()]
        cities = [entry.strip() for entry in settings.SERPAPI_CITIES if entry.strip()]
        if not queries or not cities:
            logger.info("serpapi_google_jobs_skipped_empty_queries_or_cities")
            return []

        jobs: list[dict[str, Any]] = []
        for city in cities:
            for query_term in queries:
                query = f"{query_term} jobs in {city} India"
                next_page_token: str | None = None
                for page_number in range(1, max_pages + 1):
                    params: dict[str, Any] = {
                        "engine": "google_jobs",
                        "q": query,
                        "hl": "en",
                        "gl": "in",
                        "api_key": api_key,
                    }
                    if next_page_token:
                        params["next_page_token"] = next_page_token
                    try:
                        payload = await JobIngestionService._http_json(base_url, params=params)
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(
                            "serpapi_google_jobs_fetch_failed query=%s page=%s error=%s",
                            query,
                            page_number,
                            exc,
                        )
                        break

                    result_items = payload.get("jobs_results") or []
                    for item in result_items:
                        title = JobIngestionService._normalize_text(item.get("title"))
                        company = JobIngestionService._normalize_text(item.get("company_name"))
                        location = JobIngestionService._normalize_text(item.get("location"))
                        job_id = JobIngestionService._normalize_text(item.get("job_id"))

                        apply_options = item.get("apply_options") or []
                        apply_url: str | None = None
                        if isinstance(apply_options, list):
                            for option in apply_options:
                                if not isinstance(option, dict):
                                    continue
                                candidate_url = JobIngestionService._normalize_text(option.get("link"))
                                if candidate_url:
                                    apply_url = candidate_url
                                    break
                        if not apply_url:
                            related_links = item.get("related_links") or []
                            if isinstance(related_links, list):
                                for link_item in related_links:
                                    if not isinstance(link_item, dict):
                                        continue
                                    candidate_url = JobIngestionService._normalize_text(link_item.get("link"))
                                    if candidate_url:
                                        apply_url = candidate_url
                                        break

                        if not title or not company or not apply_url:
                            continue

                        highlights = item.get("job_highlights") or []
                        highlight_lines: list[str] = []
                        if isinstance(highlights, list):
                            for section in highlights:
                                if not isinstance(section, dict):
                                    continue
                                items = section.get("items") or []
                                if isinstance(items, list):
                                    highlight_lines.extend([str(entry).strip() for entry in items if entry])
                        description = JobIngestionService._normalize_text(
                            "\n".join([line for line in highlight_lines if line])
                        )
                        if not description:
                            description = f"{title} role at {company}. Source: {item.get('via') or 'Google Jobs'}"

                        detected_extensions = item.get("detected_extensions") or {}
                        if not isinstance(detected_extensions, dict):
                            detected_extensions = {}

                        posted_at = JobIngestionService._parse_datetime(
                            detected_extensions.get("posted_at")
                        ) or JobIngestionService._parse_relative_posted_text(
                            JobIngestionService._normalize_text(detected_extensions.get("posted_at"))
                        )
                        employment_type = JobIngestionService._normalize_text(
                            detected_extensions.get("schedule_type")
                        )

                        source_via = JobIngestionService._normalize_text(item.get("via"))
                        source_name = (
                            f"{JobIngestionService.SOURCE_SERPAPI_GOOGLE_JOBS}/{source_via}"
                            if source_via
                            else JobIngestionService.SOURCE_SERPAPI_GOOGLE_JOBS
                        )
                        source_base_url = (
                            f"{urlparse(apply_url).scheme}://{urlparse(apply_url).netloc}"
                            if urlparse(apply_url).scheme and urlparse(apply_url).netloc
                            else "https://serpapi.com"
                        )

                        jobs.append(
                            {
                                "title": title,
                                "company": company,
                                "description": description,
                                "location": location or city,
                                "job_country": "India"
                                if location and "india" in location.lower()
                                else None,
                                "employment_type": employment_type,
                                "salary_range": JobIngestionService._normalize_text(
                                    detected_extensions.get("salary")
                                ),
                                "source": source_name,
                                "source_base_url": source_base_url,
                                "job_url": apply_url,
                                "external_id": job_id,
                                "posted_at": posted_at,
                                "search_keyword": query_term,
                                "search_location": city,
                                "remote_allowed": bool(
                                    location and "remote" in location.lower()
                                ),
                                "hiring_locations": location or city,
                            }
                        )

                    next_page_token = (
                        (payload.get("serpapi_pagination") or {}).get("next_page_token")
                    )
                    if not next_page_token:
                        break
        logger.info("serpapi_google_jobs_fetched count=%s", len(jobs))
        return jobs

    @staticmethod
    async def _fetch_arbeitnow_jobs() -> list[dict[str, Any]]:
        url = settings.ARBEITNOW_API_URL
        jobs: list[dict[str, Any]] = []
        next_url = url
        pages = 0
        while next_url and pages < max(1, settings.ARBEITNOW_MAX_PAGES):
            pages += 1
            try:
                payload = await JobIngestionService._http_json(next_url)
            except Exception as exc:  # noqa: BLE001
                logger.warning("arbeitnow_fetch_failed page=%s error=%s", pages, exc)
                break

            for item in payload.get("data", []):
                title = JobIngestionService._normalize_text(item.get("title"))
                company = JobIngestionService._normalize_text(item.get("company_name"))
                description = JobIngestionService._normalize_text(item.get("description"))
                job_url = JobIngestionService._normalize_text(item.get("url"))
                if not title or not company or not description or not job_url:
                    continue

                location = JobIngestionService._normalize_text(item.get("location"))
                tags = item.get("tags") or []
                tags_text = " ".join(str(tag) for tag in tags)
                remote_allowed = "remote" in (location or "").lower() or "remote" in tags_text.lower()
                jobs.append(
                    {
                        "title": title,
                        "company": company,
                        "description": description,
                        "location": location,
                        "job_country": "India" if "india" in (location or "").lower() else None,
                        "employment_type": JobIngestionService._normalize_text(
                            ", ".join([str(v) for v in (item.get("job_types") or []) if v])
                        ),
                        "salary_range": None,
                        "source": JobIngestionService.SOURCE_ARBEITNOW,
                        "source_base_url": "https://www.arbeitnow.com",
                        "job_url": job_url,
                        "external_id": JobIngestionService._normalize_text(item.get("slug")),
                        "posted_at": JobIngestionService._parse_datetime(item.get("created_at")),
                        "search_keyword": None,
                        "search_location": "India",
                        "remote_allowed": remote_allowed,
                        "hiring_locations": tags_text,
                    }
                )

            next_url = (payload.get("links") or {}).get("next")
        logger.info("arbeitnow_jobs_fetched count=%s", len(jobs))
        return jobs

    @staticmethod
    async def _fetch_remotive_jobs() -> list[dict[str, Any]]:
        url = settings.REMOTIVE_API_URL
        try:
            payload = await JobIngestionService._http_json(url)
        except Exception as exc:  # noqa: BLE001
            logger.warning("remotive_fetch_failed error=%s", exc)
            return []

        jobs: list[dict[str, Any]] = []
        for item in payload.get("jobs", []):
            title = JobIngestionService._normalize_text(item.get("title"))
            company = JobIngestionService._normalize_text(item.get("company_name"))
            description = JobIngestionService._normalize_text(item.get("description"))
            job_url = JobIngestionService._normalize_text(item.get("url"))
            if not title or not company or not description or not job_url:
                continue

            candidate_location = JobIngestionService._normalize_text(
                item.get("candidate_required_location")
            )
            jobs.append(
                {
                    "title": title,
                    "company": company,
                    "description": description,
                    "location": candidate_location or "Remote",
                    "job_country": (
                        "India"
                        if candidate_location and "india" in candidate_location.lower()
                        else None
                    ),
                    "employment_type": JobIngestionService._normalize_text(item.get("job_type")),
                    "salary_range": JobIngestionService._normalize_text(item.get("salary")),
                    "source": JobIngestionService.SOURCE_REMOTIVE,
                    "source_base_url": "https://remotive.com",
                    "job_url": job_url,
                    "external_id": str(item.get("id")) if item.get("id") else None,
                    "posted_at": JobIngestionService._parse_datetime(item.get("publication_date")),
                    "search_keyword": None,
                    "search_location": "India",
                    "remote_allowed": True,
                    "hiring_locations": candidate_location or "",
                }
            )
        logger.info("remotive_jobs_fetched count=%s", len(jobs))
        return jobs

    @staticmethod
    async def _fetch_internshala_search_jobs() -> list[dict[str, Any]]:
        terms = [entry.strip() for entry in settings.INTERNSHALA_QUERY_TERMS if entry.strip()]
        if not terms:
            terms = ["software-development", "python", "machine-learning"]
        max_pages = max(1, int(settings.INTERNSHALA_MAX_PAGES))
        jobs: list[dict[str, Any]] = []

        link_pattern = re.compile(
            r"<a[^>]*class=\"job-title-href\"[^>]*href=\"(?P<href>/internship/detail/[^\"]+)\"[^>]*>(?P<title>.*?)</a>",
            flags=re.IGNORECASE | re.DOTALL,
        )
        company_pattern = re.compile(
            r"<h4[^>]*class=\"company-name\"[^>]*>(?P<company>.*?)</h4>",
            flags=re.IGNORECASE | re.DOTALL,
        )
        location_pattern = re.compile(
            r"<div[^>]*class=\"row-1-item locations\"[^>]*>.*?<a>(?P<location>.*?)</a>",
            flags=re.IGNORECASE | re.DOTALL,
        )
        posted_pattern = re.compile(
            r"<div[^>]*class=\"status.*?\"[^>]*>(?P<posted>.*?)</div>",
            flags=re.IGNORECASE | re.DOTALL,
        )

        endpoint_modes = [
            {
                "path": "internships",
                "source": JobIngestionService.SOURCE_INTERNSHALA_SEARCH,
                "employment_type": "Internship",
                "is_internship": True,
                "is_fresher_friendly": True,
            },
            {
                "path": "jobs",
                "source": JobIngestionService.SOURCE_INTERNSHALA_JOBS_SEARCH,
                "employment_type": "Full-time",
                "is_internship": False,
                "is_fresher_friendly": True,
            },
        ]

        for mode in endpoint_modes:
            for term in terms:
                for page in range(1, max_pages + 1):
                    url = f"https://internshala.com/{mode['path']}/keywords-{term}/page-{page}"
                    try:
                        html = await JobIngestionService._http_text(
                            url,
                            headers={
                                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                            },
                        )
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(
                            "internshala_search_fetch_failed mode=%s term=%s page=%s error=%s",
                            mode["path"],
                            term,
                            page,
                            exc,
                        )
                        break

                    seen_on_page = 0
                    for match in link_pattern.finditer(html):
                        href = (match.group("href") or "").strip()
                        title = re.sub(r"<[^>]+>", " ", match.group("title") or "").strip()
                        if not href or not title:
                            continue
                        job_url = f"https://internshala.com{href}"
                        segment = html[match.start() : match.start() + 2800]
                        company_match = company_pattern.search(segment)
                        company = (
                            re.sub(r"<[^>]+>", " ", company_match.group("company")).strip()
                            if company_match
                            else "Internshala Employer"
                        )
                        location_match = location_pattern.search(segment)
                        location = (
                            re.sub(r"<[^>]+>", " ", location_match.group("location")).strip()
                            if location_match
                            else "India"
                        )
                        posted_match = posted_pattern.search(segment)
                        posted_text = (
                            re.sub(r"<[^>]+>", " ", posted_match.group("posted")).strip()
                            if posted_match
                            else None
                        )
                        posted_at = JobIngestionService._parse_relative_posted_text(posted_text)

                        employment_type = str(mode["employment_type"])
                        is_internship = bool(mode["is_internship"])
                        if "intern" in title.lower() and employment_type != "Internship":
                            employment_type = "Internship"
                            is_internship = True

                        jobs.append(
                            {
                                "title": title,
                                "company": company,
                                "description": (
                                    f"{title} {'internship' if is_internship else 'job'} opportunity at {company}. "
                                    f"Found on Internshala {mode['path']} listing."
                                ),
                                "location": location or "India",
                                "job_country": "India",
                                "employment_type": employment_type,
                                "salary_range": None,
                                "source": str(mode["source"]),
                                "source_base_url": "https://internshala.com",
                                "job_url": job_url,
                                "external_id": job_url,
                                "posted_at": posted_at,
                                "search_keyword": term,
                                "search_location": "India",
                                "remote_allowed": "remote" in (location or "").lower(),
                                "hiring_locations": "India",
                                "is_internship": is_internship,
                                "is_fresher_friendly": bool(mode["is_fresher_friendly"]),
                            }
                        )
                        seen_on_page += 1

                    if seen_on_page == 0:
                        break

        logger.info("internshala_search_jobs_fetched count=%s", len(jobs))
        return jobs

    @staticmethod
    async def _fetch_internshala_rss_jobs() -> list[dict[str, Any]]:
        try:
            xml_text = await JobIngestionService._http_text(settings.INTERNSHALA_RSS_URL)
        except Exception as exc:  # noqa: BLE001
            logger.warning("internshala_rss_fetch_failed error=%s", exc)
            return []

        def _items_from_regex(payload: str) -> list[dict[str, str]]:
            items: list[dict[str, str]] = []
            chunks = re.findall(r"<item>(.*?)</item>", payload, flags=re.IGNORECASE | re.DOTALL)
            for chunk in chunks:
                title_match = re.search(r"<title><!\[CDATA\[(.*?)\]\]></title>", chunk, flags=re.DOTALL)
                if not title_match:
                    title_match = re.search(r"<title>(.*?)</title>", chunk, flags=re.DOTALL)
                link_match = re.search(r"<link>(.*?)</link>", chunk, flags=re.DOTALL)
                desc_match = re.search(
                    r"<description><!\[CDATA\[(.*?)\]\]></description>",
                    chunk,
                    flags=re.DOTALL,
                )
                if not desc_match:
                    desc_match = re.search(r"<description>(.*?)</description>", chunk, flags=re.DOTALL)
                date_match = re.search(r"<pubDate>(.*?)</pubDate>", chunk, flags=re.DOTALL)
                if not title_match or not link_match:
                    continue
                items.append(
                    {
                        "title": title_match.group(1).strip(),
                        "link": link_match.group(1).strip(),
                        "description": (desc_match.group(1).strip() if desc_match else ""),
                        "pubDate": (date_match.group(1).strip() if date_match else ""),
                    }
                )
            return items

        def _items_from_html(payload: str) -> list[dict[str, str]]:
            items: list[dict[str, str]] = []
            link_pattern = re.compile(
                r"<a[^>]*class=\"job-title-href\"[^>]*href=\"(?P<href>/internship/detail/[^\"]+)\"[^>]*>(?P<title>.*?)</a>",
                flags=re.IGNORECASE | re.DOTALL,
            )
            seen_urls: set[str] = set()
            for match in link_pattern.finditer(payload):
                href = match.group("href")
                title = re.sub(r"<[^>]+>", " ", match.group("title")).strip()
                if not href or not title:
                    continue
                job_url = f"https://internshala.com{href}".strip()
                if job_url in seen_urls:
                    continue
                seen_urls.add(job_url)

                segment = payload[match.start() : match.start() + 2500]
                company_match = re.search(
                    r"<h4[^>]*class=\"company-name\"[^>]*>(?P<company>.*?)</h4>",
                    segment,
                    flags=re.IGNORECASE | re.DOTALL,
                )
                company = (
                    re.sub(r"<[^>]+>", " ", company_match.group("company")).strip()
                    if company_match
                    else "Internshala Employer"
                )
                location_match = re.search(
                    r"<div[^>]*class=\"row-1-item locations\"[^>]*>.*?<a>(?P<location>.*?)</a>",
                    segment,
                    flags=re.IGNORECASE | re.DOTALL,
                )
                location = (
                    re.sub(r"<[^>]+>", " ", location_match.group("location")).strip()
                    if location_match
                    else "India"
                )

                items.append(
                    {
                        "title": title,
                        "link": job_url,
                        "description": f"{title} internship at {company} in {location}",
                        "pubDate": "",
                    }
                )
            return items

        jobs: list[dict[str, Any]] = []
        feed_items: list[dict[str, Any]] = []
        try:
            root = ET.fromstring(xml_text)
            for item in root.findall(".//item"):
                feed_items.append(
                    {
                        "title": item.findtext("title"),
                        "description": item.findtext("description"),
                        "link": item.findtext("link"),
                        "pubDate": item.findtext("pubDate"),
                    }
                )
        except ET.ParseError as exc:
            logger.warning("internshala_rss_parse_failed_using_regex_fallback error=%s", exc)
            feed_items = _items_from_regex(xml_text)
            if not feed_items and "<html" in xml_text.lower():
                feed_items = _items_from_html(xml_text)

        for item in feed_items:
            title = JobIngestionService._normalize_text(item.get("title"))
            description = JobIngestionService._normalize_text(item.get("description"))
            job_url = JobIngestionService._normalize_text(item.get("link"))
            posted_at = JobIngestionService._parse_datetime(item.get("pubDate"))
            if not title or not description or not job_url:
                continue

            company_match = re.search(r"\bat\s+([A-Za-z0-9&.,'()\- ]+)", title)
            company = JobIngestionService._normalize_text(
                company_match.group(1) if company_match else None
            )
            if not company:
                company = "Internshala Employer"

            location = None
            for marker in ("Location:", "location:"):
                if marker in description:
                    fragment = description.split(marker, 1)[1]
                    location = JobIngestionService._normalize_text(fragment.split("|", 1)[0])
                    break

            jobs.append(
                {
                    "title": title,
                    "company": company,
                    "description": description,
                    "location": location or "India",
                    "job_country": "India",
                    "employment_type": "Internship",
                    "salary_range": None,
                    "source": JobIngestionService.SOURCE_INTERNSHALA_RSS,
                    "source_base_url": "https://internshala.com",
                    "job_url": job_url,
                    "external_id": job_url,
                    "posted_at": posted_at,
                    "search_keyword": "internship",
                    "search_location": "India",
                    "remote_allowed": "remote" in description.lower(),
                    "hiring_locations": "India",
                    "is_internship": True,
                }
            )
        logger.info("internshala_rss_jobs_fetched count=%s", len(jobs))
        return jobs

    @staticmethod
    async def _get_or_create_source(
        session: AsyncSession,
        source_name: str,
        source_base_url: str,
    ) -> JobSource:
        normalized_name = source_name.strip()
        query = select(JobSource).where(JobSource.name == normalized_name)
        existing = (await session.execute(query)).scalar_one_or_none()
        if existing:
            existing.is_active = True
            if existing.base_url != source_base_url:
                existing.base_url = source_base_url
                await session.flush()
            return existing

        source = JobSource(
            name=normalized_name,
            base_url=source_base_url,
            is_active=True,
        )
        session.add(source)
        await session.flush()
        return source

    @staticmethod
    def _existing_job_query(
        *,
        source_id: UUID,
        normalized_url: str,
        external_id: str | None,
    ):
        url_clause = Job.job_url == normalized_url
        clauses = [url_clause]
        if external_id:
            clauses.append(and_(Job.source_id == source_id, Job.external_id == external_id))
        return select(Job).where(or_(*clauses))

    @staticmethod
    async def ingest_job(
        session: AsyncSession,
        raw_job: JobIngestRequest,
        *,
        embed_on_ingest: bool | None = None,
    ) -> tuple[Job, bool]:
        """Ingest a single normalized job payload, returning (job, created)."""
        should_embed = (
            settings.JOB_INGEST_SYNC_EMBEDDING
            if embed_on_ingest is None
            else bool(embed_on_ingest)
        )
        normalized_url = JobIngestionService._normalize_url(str(raw_job.job_url))
        external_id = JobIngestionService._normalize_external_id(raw_job.external_id)

        title = JobIngestionService._normalize_text(raw_job.title) or raw_job.title
        company = JobIngestionService._normalize_text(raw_job.company) or raw_job.company
        location = JobIngestionService._normalize_text(raw_job.location)
        description = JobIngestionService._normalize_text(raw_job.description) or raw_job.description
        employment_type = JobIngestionService._normalize_text(raw_job.employment_type)
        salary_range = JobIngestionService._normalize_text(raw_job.salary_range)
        posted_at = JobIngestionService._normalize_posted_at(raw_job.posted_at)
        posted_at_aware = JobIngestionService._normalize_tz_aware(raw_job.posted_at)
        search_keyword = JobIngestionService._normalize_text(raw_job.search_keyword)
        search_location = JobIngestionService._normalize_text(raw_job.search_location)
        discovered_at = raw_job.discovered_at or datetime.now(timezone.utc)
        skill_match_score = raw_job.skill_match_score

        location_info = IndiaJobIntelligence.parse_location(location, description)
        source_name_lower = (raw_job.source_name or "").strip().lower()
        trusted_source_tokens = (
            "internshala",
            "naukri",
            "indeed india",
            "linkedin india",
            "jsearch",
            "adzuna",
            "serpapi",
            "greenhouse",
            "lever",
            "workday",
            "ashby",
            "smartrecruiters",
            "careerpage",
        )
        source_is_trusted = any(token in source_name_lower for token in trusted_source_tokens)
        allow_global_cse_fallback = source_is_trusted and JobIngestionService._is_cse_relevant_role(
            title,
            description,
        )
        if (
            not location_info.is_india_focused
            and (raw_job.job_country or "").lower() != "india"
            and not raw_job.is_india_focused
            and not raw_job.is_india_job
            and not allow_global_cse_fallback
        ):
            raise ValueError("Job rejected: non-India location.")

        quality_info = IndiaJobIntelligence.evaluate_quality(
            job_url=normalized_url,
            company=company,
            description=description,
            posted_at=posted_at_aware,
            salary_range=salary_range,
        )
        if not quality_info.is_allowed:
            raise ValueError(f"Job rejected by quality filter: {quality_info.reason}")

        source_base_url = str(raw_job.source_base_url)
        source = await JobIngestionService._get_or_create_source(
            session=session,
            source_name=raw_job.source_name,
            source_base_url=source_base_url,
        )

        existing_query = JobIngestionService._existing_job_query(
            source_id=source.id,
            normalized_url=normalized_url,
            external_id=external_id,
        )
        existing = (await session.execute(existing_query)).scalar_one_or_none()
        if existing:
            updated = False
            if not existing.embedding and should_embed:
                try:
                    embedding_input = f"{title}\n{company}\n{location or ''}\n{description}"
                    embedding = await generate_embedding(embedding_input)
                    existing.embedding = JobIngestionService._normalize_embedding_dimension(embedding)
                    updated = True
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "job_embedding_generation_skipped_existing job_id=%s error=%s",
                        existing.id,
                        exc,
                    )
            if not existing.external_id and external_id:
                existing.external_id = external_id
                updated = True
            if not existing.source_name:
                existing.source_name = raw_job.source_name
                updated = True
            if existing.is_active is not True:
                existing.is_active = True
                updated = True
            if existing.discovered_at is None:
                existing.discovered_at = discovered_at
                updated = True
            if existing.posted_at is None and posted_at:
                existing.posted_at = posted_at
                updated = True
            if not existing.job_country:
                existing.job_country = raw_job.job_country or location_info.country or "India"
                updated = True
            if not existing.job_city:
                existing.job_city = raw_job.job_city or location_info.city
                updated = True
            if not existing.is_india_focused:
                existing.is_india_focused = raw_job.is_india_focused or location_info.is_india_focused
                updated = True
            if not existing.is_india_job:
                existing.is_india_job = (
                    raw_job.is_india_job or raw_job.is_india_focused or location_info.is_india_focused
                )
                updated = True
            if existing.company_reputation_score is None:
                existing.company_reputation_score = IndiaJobIntelligence.company_reputation_score(
                    company=company,
                    job_url=normalized_url,
                    is_verified_job=existing.is_verified_company or existing.is_verified_job,
                )
                updated = True
            if updated:
                await session.commit()
                await session.refresh(existing)
            return existing, False

        experience_info = IndiaJobIntelligence.classify_experience(title, description)
        salary_min_inr, salary_max_inr = (raw_job.salary_min_inr, raw_job.salary_max_inr)
        if salary_min_inr is None and salary_max_inr is None:
            salary_min_inr, salary_max_inr = IndiaJobIntelligence.normalize_salary_to_inr(salary_range)

        is_verified_job = raw_job.is_verified_job or quality_info.is_verified_job
        is_verified_company = raw_job.is_verified_company or raw_job.is_verified_job or is_verified_job
        company_reputation_score = (
            raw_job.company_reputation_score
            if raw_job.company_reputation_score is not None
            else IndiaJobIntelligence.company_reputation_score(
                company=company,
                job_url=normalized_url,
                is_verified_job=is_verified_company,
            )
        )
        ats_platform = raw_job.ats_platform or AutoApplyPlatformDetector.detect_platform(
            normalized_url,
            raw_job.source_name,
        )
        job_country = raw_job.job_country or location_info.country
        job_city = raw_job.job_city or location_info.city

        embedding: list[float] | None = None
        if should_embed:
            try:
                embedding_input = f"{title}\n{company}\n{location or ''}\n{description}"
                embedding = JobIngestionService._normalize_embedding_dimension(
                    await generate_embedding(embedding_input)
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "job_embedding_generation_skipped_new title=%s company=%s error=%s",
                    title,
                    company,
                    exc,
                )

        job = Job(
            source_id=source.id,
            source_name=source.name,
            title=title,
            company=company,
            location=location,
            description=description,
            job_url=normalized_url,
            external_id=external_id,
            employment_type=employment_type,
            salary_range=salary_range,
            salary_min_inr=salary_min_inr,
            salary_max_inr=salary_max_inr,
            posted_at=posted_at,
            search_keyword=search_keyword,
            search_location=search_location,
            job_country=job_country,
            job_city=job_city,
            experience_min=raw_job.experience_min
            if raw_job.experience_min is not None
            else experience_info.experience_min,
            experience_max=raw_job.experience_max
            if raw_job.experience_max is not None
            else experience_info.experience_max,
            is_internship=raw_job.is_internship or experience_info.is_internship,
            is_fresher_friendly=raw_job.is_fresher_friendly or experience_info.is_fresher_friendly,
            is_verified_job=is_verified_job,
            is_india_focused=raw_job.is_india_focused or location_info.is_india_focused,
            is_india_job=raw_job.is_india_job or raw_job.is_india_focused or location_info.is_india_focused,
            is_verified_company=is_verified_company,
            ats_platform=ats_platform,
            company_reputation_score=company_reputation_score,
            discovered_at=discovered_at,
            skill_match_score=skill_match_score,
            embedding=embedding,
            is_active=True,
        )
        session.add(job)

        try:
            await session.commit()
            await session.refresh(job)
            logger.info(
                "job_ingested id=%s source=%s title=%s created=true",
                job.id,
                source.name,
                job.title,
            )
            return job, True
        except IntegrityError:
            await session.rollback()
            existing = (await session.execute(existing_query)).scalar_one_or_none()
            if existing is not None:
                if existing.is_active is not True:
                    existing.is_active = True
                    await session.commit()
                return existing, False
            raise

    @staticmethod
    async def fetch_from_sources() -> dict[str, list[dict[str, Any]]]:
        """Fetch normalized jobs from all configured external API sources."""
        timeout_seconds = max(5, int(settings.JOB_SOURCE_FETCH_TIMEOUT_SECONDS))
        fetchers: list[tuple[str, Any]] = [
            (JobIngestionService.SOURCE_ADZUNA, JobIngestionService._fetch_adzuna_jobs),
            (JobIngestionService.SOURCE_JSEARCH, JobIngestionService._fetch_jsearch_jobs),
            (
                JobIngestionService.SOURCE_SERPAPI_GOOGLE_JOBS,
                JobIngestionService._fetch_serpapi_google_jobs,
            ),
            (
                JobIngestionService.SOURCE_INTERNSHALA_SEARCH,
                JobIngestionService._fetch_internshala_search_jobs,
            ),
            (JobIngestionService.SOURCE_INTERNSHALA_RSS, JobIngestionService._fetch_internshala_rss_jobs),
        ]

        async def _safe_fetch(source_name: str, fetcher) -> tuple[str, list[dict[str, Any]]]:
            timeout_for_source = timeout_seconds
            if source_name == JobIngestionService.SOURCE_INTERNSHALA_SEARCH:
                timeout_for_source = timeout_seconds * 3
            try:
                result = await asyncio.wait_for(fetcher(), timeout=timeout_for_source)
                logger.info("job_source_fetch_completed source=%s count=%s", source_name, len(result))
                return source_name, result
            except TimeoutError:
                logger.warning(
                    "job_source_fetch_timeout source=%s timeout_seconds=%s",
                    source_name,
                    timeout_for_source,
                )
                return source_name, []
            except Exception as exc:  # noqa: BLE001
                logger.exception("job_source_fetch_failed source=%s error=%s", source_name, exc)
                return source_name, []

        pairs = await asyncio.gather(
            *[_safe_fetch(source_name, fetcher) for source_name, fetcher in fetchers]
        )
        return {source_name: result for source_name, result in pairs}

    @staticmethod
    async def ingest_normalized_jobs(
        session: AsyncSession,
        normalized_jobs: Iterable[dict[str, Any]],
        *,
        embed_on_ingest: bool | None = None,
    ) -> dict[str, Any]:
        """Ingest pre-normalized jobs with dedupe and India filter checks."""
        deduplicated_batch = 0
        seen_urls: set[str] = set()
        seen_source_external_ids: set[tuple[str, str]] = set()
        unique_jobs: list[dict[str, Any]] = []
        source_counts: dict[str, int] = {}

        for item in normalized_jobs:
            raw_url = JobIngestionService._normalize_text(item.get("job_url"))
            title = JobIngestionService._normalize_text(item.get("title"))
            company = JobIngestionService._normalize_text(item.get("company"))
            description = JobIngestionService._normalize_text(item.get("description"))
            if not raw_url or not title or not company or not description:
                deduplicated_batch += 1
                continue

            normalized_url = JobIngestionService._normalize_url(raw_url)
            location = JobIngestionService._normalize_text(item.get("location"))
            source_name = JobIngestionService._normalize_text(item.get("source")) or "Unknown Source"
            external_id = JobIngestionService._normalize_external_id(item.get("external_id"))
            external_key = (source_name.casefold(), external_id.casefold()) if external_id else None

            if normalized_url in seen_urls:
                deduplicated_batch += 1
                continue
            if external_key and external_key in seen_source_external_ids:
                deduplicated_batch += 1
                continue

            seen_urls.add(normalized_url)
            if external_key:
                seen_source_external_ids.add(external_key)
            source_counts[source_name] = source_counts.get(source_name, 0) + 1

            copied = dict(item)
            copied["title"] = title
            copied["company"] = company
            copied["description"] = description
            copied["location"] = location
            copied["job_url"] = normalized_url
            copied["source"] = source_name
            copied["external_id"] = external_id
            unique_jobs.append(copied)

        inserted = 0
        duplicates = 0
        failed = 0
        filtered_out = 0

        for item in unique_jobs:
            try:
                if not JobIngestionService._is_india_eligible(item):
                    filtered_out += 1
                    continue

                job_url = item["job_url"]
                source_base_url = (
                    JobIngestionService._normalize_text(item.get("source_base_url"))
                    or JobIngestionService._base_url_from_job_url(job_url)
                )
                location = JobIngestionService._normalize_text(item.get("location"))
                description = JobIngestionService._normalize_text(item.get("description")) or (
                    f"{item['title']} at {item['company']}."
                )
                if len(description) < 80:
                    description = (
                        f"{description}\nRole: {item['title']} at {item['company']}."
                        f" Apply using source link {job_url}."
                    )
                posted_at = JobIngestionService._parse_datetime(item.get("posted_at"))

                location_info = IndiaJobIntelligence.parse_location(location, description)
                is_india_focused = bool(
                    JobIngestionService._bool_value(item.get("is_india_focused"), default=False)
                    or JobIngestionService._bool_value(item.get("is_india_job"), default=False)
                    or location_info.is_india_focused
                )

                payload = JobIngestRequest(
                    source_name=item["source"],
                    source_base_url=source_base_url,
                    title=item["title"],
                    company=item["company"],
                    description=description,
                    location=location,
                    job_url=job_url,
                    external_id=item.get("external_id"),
                    employment_type=JobIngestionService._normalize_text(item.get("employment_type")),
                    salary_range=JobIngestionService._normalize_text(item.get("salary_range")),
                    salary_min_inr=item.get("salary_min_inr"),
                    salary_max_inr=item.get("salary_max_inr"),
                    posted_at=posted_at,
                    search_keyword=JobIngestionService._normalize_text(item.get("search_keyword")),
                    search_location=JobIngestionService._normalize_text(
                        item.get("search_location") or "India"
                    ),
                    job_country=JobIngestionService._normalize_text(
                        item.get("job_country")
                        or ("India" if location_info.is_india_focused else None)
                    ),
                    job_city=JobIngestionService._normalize_text(item.get("job_city")),
                    experience_min=item.get("experience_min"),
                    experience_max=item.get("experience_max"),
                    is_internship=JobIngestionService._bool_value(item.get("is_internship"), default=False),
                    is_fresher_friendly=JobIngestionService._bool_value(
                        item.get("is_fresher_friendly"),
                        default=False,
                    ),
                    is_verified_job=JobIngestionService._bool_value(item.get("is_verified_job"), default=False),
                    is_india_focused=is_india_focused,
                    is_india_job=is_india_focused,
                    is_verified_company=JobIngestionService._bool_value(
                        item.get("is_verified_company"),
                        default=JobIngestionService._bool_value(item.get("is_verified_job"), default=False),
                    ),
                    ats_platform=JobIngestionService._normalize_text(item.get("ats_platform")),
                    company_reputation_score=item.get("company_reputation_score"),
                    discovered_at=datetime.now(timezone.utc),
                )
                _, created = await JobIngestionService.ingest_job(
                    session,
                    payload,
                    embed_on_ingest=embed_on_ingest,
                )
                if created:
                    inserted += 1
                else:
                    duplicates += 1
            except ValueError as exc:
                filtered_out += 1
                logger.info(
                    "job_ingest_filtered source=%s job_url=%s reason=%s",
                    item.get("source"),
                    item.get("job_url"),
                    exc,
                )
            except Exception as exc:  # noqa: BLE001
                failed += 1
                logger.exception(
                    "job_ingest_failed source=%s job_url=%s error=%s",
                    item.get("source"),
                    item.get("job_url"),
                    exc,
                )

        summary = {
            "status": "completed",
            "fetched_total": len(unique_jobs),
            "deduplicated_batch": deduplicated_batch,
            "filtered_out": filtered_out,
            "inserted": inserted,
            "duplicates": duplicates,
            "failed": failed,
            "jobs_added": inserted,
            "sources": source_counts,
        }
        logger.info("job_ingestion_summary %s", summary)
        return summary

    @staticmethod
    async def ingest_from_sources(session: AsyncSession) -> dict[str, Any]:
        fetched_by_source = await JobIngestionService.fetch_from_sources()
        all_jobs: list[dict[str, Any]] = []
        for jobs in fetched_by_source.values():
            all_jobs.extend(jobs)

        summary = await JobIngestionService.ingest_normalized_jobs(
            session,
            all_jobs,
            embed_on_ingest=settings.JOB_INGEST_SYNC_EMBEDDING,
        )
        deactivated_legacy = await JobIngestionService.deactivate_disallowed_sources(session)
        summary["sources"] = {name: len(items) for name, items in fetched_by_source.items()}
        summary["fetched_total"] = sum(len(items) for items in fetched_by_source.values())
        summary["embed_on_ingest"] = bool(settings.JOB_INGEST_SYNC_EMBEDDING)
        summary["deactivated_legacy_sources"] = deactivated_legacy
        return summary

    @staticmethod
    async def ingest_jobs(
        session: AsyncSession,
        raw_jobs: Iterable[JobIngestRequest],
        *,
        embed_on_ingest: bool | None = None,
    ) -> list[tuple[Job, bool]]:
        """Batch ingestion helper for validated payloads."""
        results: list[tuple[Job, bool]] = []
        for item in raw_jobs:
            results.append(
                await JobIngestionService.ingest_job(
                    session,
                    item,
                    embed_on_ingest=embed_on_ingest,
                )
            )
        return results

    @staticmethod
    async def deactivate_old_jobs(
        session: AsyncSession,
        *,
        days: int | None = None,
    ) -> int:
        """Deactivate stale jobs older than configured retention window."""
        days_to_use = max(7, int(days or settings.JOB_DEACTIVATE_DAYS))
        cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days_to_use)
        stmt = (
            update(Job)
            .where(
                Job.is_active.is_(True),
                func.coalesce(Job.posted_at, Job.created_at) < cutoff,
            )
            .values(is_active=False, updated_at=datetime.now(timezone.utc))
            .execution_options(synchronize_session=False)
        )
        result = await session.execute(stmt)
        await session.commit()
        deactivated = int(result.rowcount or 0)
        logger.info(
            "deactivate_old_jobs_completed days=%s deactivated=%s",
            days_to_use,
            deactivated,
        )
        return deactivated

    @staticmethod
    async def deactivate_disallowed_sources(session: AsyncSession) -> int:
        """
        Deactivate legacy/global-only sources that should not appear in India-first matching.
        """
        if not JobIngestionService.DISALLOWED_LEGACY_SOURCES:
            return 0
        stmt = (
            update(Job)
            .where(
                Job.is_active.is_(True),
                Job.source_name.in_(list(JobIngestionService.DISALLOWED_LEGACY_SOURCES)),
            )
            .values(is_active=False, updated_at=datetime.now(timezone.utc))
            .execution_options(synchronize_session=False)
        )
        result = await session.execute(stmt)
        await session.commit()
        return int(result.rowcount or 0)

    @staticmethod
    async def backfill_missing_embeddings(
        session: AsyncSession,
        *,
        limit: int | None = None,
        concurrency: int | None = None,
    ) -> dict[str, int]:
        """Generate embeddings for jobs missing vectors in bounded async batches."""
        batch_size = max(1, int(limit or settings.JOB_EMBEDDING_BACKFILL_BATCH_SIZE))
        max_concurrency = max(1, int(concurrency or settings.JOB_EMBEDDING_BACKFILL_CONCURRENCY))

        jobs = (
            (
                await session.execute(
                    select(Job)
                    .where(Job.embedding.is_(None))
                    .order_by(Job.created_at.desc())
                    .limit(batch_size)
                )
            )
            .scalars()
            .all()
        )
        if not jobs:
            return {"processed": 0, "updated": 0, "failed": 0}

        semaphore = asyncio.Semaphore(max_concurrency)

        async def _embed(job: Job) -> tuple[UUID, list[float] | None, str | None]:
            async with semaphore:
                try:
                    embedding_input = (
                        f"{job.title}\n{job.company}\n{job.location or ''}\n{job.description or ''}"
                    )
                    vector = await generate_embedding(embedding_input)
                    normalized = JobIngestionService._normalize_embedding_dimension(vector)
                    return job.id, normalized, None
                except Exception as exc:  # noqa: BLE001
                    return job.id, None, str(exc)

        results = await asyncio.gather(*[_embed(job) for job in jobs])
        by_id: dict[UUID, Job] = {job.id: job for job in jobs}

        updated = 0
        failed = 0
        for job_id, vector, error in results:
            if vector is None:
                failed += 1
                logger.warning("job_embedding_backfill_failed job_id=%s error=%s", job_id, error)
                continue
            by_id[job_id].embedding = vector
            updated += 1

        await session.commit()
        logger.info(
            "job_embedding_backfill_completed processed=%s updated=%s failed=%s",
            len(jobs),
            updated,
            failed,
        )
        return {"processed": len(jobs), "updated": updated, "failed": failed}

    @staticmethod
    async def get_recent_jobs(session: AsyncSession, limit: int = 20) -> list[Job]:
        query = (
            select(Job)
            .options(selectinload(Job.source))
            .where(
                Job.is_active.is_(True),
                or_(Job.job_country == "India", Job.job_country.is_(None)),
            )
            .order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
            .limit(limit)
        )
        jobs = (await session.execute(query)).scalars().all()
        if jobs:
            return jobs
        relaxed_query = (
            select(Job)
            .options(selectinload(Job.source))
            .order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
            .limit(limit)
        )
        return (await session.execute(relaxed_query)).scalars().all()
