"""
India-focused job source adapters.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.job_sources.base import BaseJobSource, NormalizedJob

logger = get_logger(__name__)
settings = get_settings()


class IndiaBoardSource(BaseJobSource):
    """
    Generic India board source using search pages and JSON-LD extraction.
    """

    search_url_template: str
    search_keywords: list[str] = ["Software Engineer", "Internship", "Fresher Developer"]
    locations: list[str] = [
        "Bengaluru",
        "Hyderabad",
        "Pune",
        "Mumbai",
        "Delhi NCR",
        "Chennai",
        "Gurgaon",
        "Noida",
    ]

    async def fetch_jobs(self) -> list[NormalizedJob]:
        jobs: list[NormalizedJob] = []
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            for city in self.locations:
                for keyword in self.search_keywords:
                    query = f"{keyword} {city}"
                    search_url = self.search_url_template.format(
                        keyword=quote_plus(query),
                        location=quote_plus(city),
                    )
                    try:
                        response = await client.get(
                            search_url,
                            headers={
                                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                            },
                        )
                        response.raise_for_status()
                        extracted = self._extract_jobs_from_html(
                            html=response.text,
                            fallback_location=city,
                            search_keyword=keyword,
                        )
                        jobs.extend(extracted)
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(
                            "india_source_fetch_failed source=%s query=%s city=%s error=%s",
                            self.name,
                            keyword,
                            city,
                            exc,
                        )
        deduped: dict[str, NormalizedJob] = {job["job_url"]: job for job in jobs}
        results = list(deduped.values())
        logger.info("india_source_jobs_fetched source=%s count=%s", self.name, len(results))
        return results

    def _extract_jobs_from_html(
        self,
        *,
        html: str,
        fallback_location: str,
        search_keyword: str,
    ) -> list[NormalizedJob]:
        data = self._extract_jsonld_blocks(html)
        jobs: list[NormalizedJob] = []

        for row in data:
            title = self.clean_text(row.get("title"))
            company = self._extract_company(row)
            job_url = self.clean_text(row.get("url"))
            description = self.strip_html(row.get("description")) or ""
            location = self._extract_location(row) or fallback_location
            posted_at = self._parse_date(row.get("datePosted"))
            employment_type = self.clean_text(row.get("employmentType"))
            salary_range = self._extract_salary(row)
            external_id = self.clean_text(row.get("identifier"))

            if not title or not company or not job_url:
                continue

            jobs.append(
                NormalizedJob(
                    title=title,
                    company=company,
                    description=description,
                    location=location,
                    job_url=job_url,
                    source=self.name,
                    source_base_url=self.base_url,
                    external_id=external_id,
                    posted_at=posted_at,
                    employment_type=employment_type,
                    salary_range=salary_range,
                    search_keyword=search_keyword,
                    search_location=fallback_location,
                )
            )
        return jobs

    @staticmethod
    def _extract_jsonld_blocks(html: str) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        scripts = re.findall(
            r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>",
            html,
            flags=re.IGNORECASE | re.DOTALL,
        )
        for script in scripts:
            payload = script.strip()
            if not payload:
                continue
            try:
                obj = json.loads(payload)
            except Exception:
                continue
            stack = obj if isinstance(obj, list) else [obj]
            for item in stack:
                if not isinstance(item, dict):
                    continue
                item_type = str(item.get("@type", "")).lower()
                if item_type == "jobposting":
                    results.append(item)
                graph = item.get("@graph")
                if isinstance(graph, list):
                    for graph_item in graph:
                        if (
                            isinstance(graph_item, dict)
                            and str(graph_item.get("@type", "")).lower() == "jobposting"
                        ):
                            results.append(graph_item)
        return results

    @staticmethod
    def _extract_company(row: dict[str, Any]) -> str | None:
        organization = row.get("hiringOrganization")
        if isinstance(organization, dict):
            return BaseJobSource.clean_text(organization.get("name"))
        if isinstance(organization, str):
            return BaseJobSource.clean_text(organization)
        return None

    @staticmethod
    def _extract_location(row: dict[str, Any]) -> str | None:
        location = row.get("jobLocation")
        if isinstance(location, list) and location:
            location = location[0]
        if isinstance(location, dict):
            address = location.get("address")
            if isinstance(address, dict):
                locality = BaseJobSource.clean_text(address.get("addressLocality"))
                region = BaseJobSource.clean_text(address.get("addressRegion"))
                country = BaseJobSource.clean_text(address.get("addressCountry"))
                if locality and country:
                    return f"{locality}, {country}"
                if locality and region:
                    return f"{locality}, {region}"
                return locality or region or country
            return BaseJobSource.clean_text(location.get("name"))
        return None

    @staticmethod
    def _extract_salary(row: dict[str, Any]) -> str | None:
        base_salary = row.get("baseSalary")
        if isinstance(base_salary, dict):
            currency = BaseJobSource.clean_text(base_salary.get("currency")) or "INR"
            value = base_salary.get("value")
            if isinstance(value, dict):
                min_value = value.get("minValue")
                max_value = value.get("maxValue")
                if min_value and max_value:
                    return f"{currency} {min_value} - {max_value}"
                if min_value:
                    return f"{currency} {min_value}+"
            if isinstance(value, (int, float)):
                return f"{currency} {value}"
        return None

    @staticmethod
    def _parse_date(value: Any) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value
        if isinstance(value, str):
            candidate = value.strip().replace("Z", "+00:00")
            try:
                return datetime.fromisoformat(candidate)
            except ValueError:
                return None
        return None


class NaukriIndiaSource(IndiaBoardSource):
    name = "Naukri"
    base_url = "https://www.naukri.com"
    api_url = "https://www.naukri.com"
    search_url_template = "https://www.naukri.com/{keyword}-jobs-in-{location}"


class LinkedInIndiaSource(IndiaBoardSource):
    name = "LinkedIn India"
    base_url = "https://www.linkedin.com/jobs"
    api_url = "https://www.linkedin.com/jobs/search"
    search_url_template = "https://www.linkedin.com/jobs/search?keywords={keyword}&location={location}%2C%20India"


class IndeedIndiaSource(IndiaBoardSource):
    name = "Indeed India"
    base_url = "https://in.indeed.com"
    api_url = "https://in.indeed.com/jobs"
    search_url_template = "https://in.indeed.com/jobs?q={keyword}&l={location}%2C%20India"


class InternshalaSource(IndiaBoardSource):
    name = "Internshala"
    base_url = "https://internshala.com"
    api_url = "https://internshala.com/jobs"
    search_url_template = "https://internshala.com/jobs/keywords-{keyword}"


class GreenhouseAtsSource(IndiaBoardSource):
    name = "Greenhouse ATS"
    base_url = "https://boards.greenhouse.io"
    api_url = "https://boards.greenhouse.io"
    search_url_template = "https://boards.greenhouse.io/?query={keyword}&location={location}%2C%20India"


class LeverAtsSource(IndiaBoardSource):
    name = "Lever ATS"
    base_url = "https://jobs.lever.co"
    api_url = "https://jobs.lever.co"
    search_url_template = "https://jobs.lever.co/search?query={keyword}&location={location}%2C%20India"


class WorkdayAtsSource(IndiaBoardSource):
    name = "Workday ATS"
    base_url = "https://www.myworkdayjobs.com"
    api_url = "https://www.myworkdayjobs.com"
    search_url_template = "https://www.myworkdayjobs.com/en-US/recruiting?query={keyword}&location={location}%2C%20India"


class SmartRecruitersSource(IndiaBoardSource):
    name = "SmartRecruiters"
    base_url = "https://jobs.smartrecruiters.com"
    api_url = "https://jobs.smartrecruiters.com"
    search_url_template = "https://jobs.smartrecruiters.com/search?query={keyword}&location={location}%2C%20India"


class AshbyAtsSource(IndiaBoardSource):
    name = "Ashby ATS"
    base_url = "https://jobs.ashbyhq.com"
    api_url = "https://jobs.ashbyhq.com"
    search_url_template = "https://jobs.ashbyhq.com/?q={keyword}%20{location}%20India"


class AtsCareerPagesSource(LeverAtsSource):
    """
    Backward-compatible alias.
    """

    search_keywords = [
        "Software Engineer",
        "Data Analyst",
        "Backend Developer",
        "Internship",
    ]
