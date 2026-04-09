"""
Playwright-based company career scraper with ATS-aware extraction.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime
from typing import Any
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger

try:
    from playwright.async_api import TimeoutError as PlaywrightTimeoutError
    from playwright.async_api import async_playwright
except Exception:  # noqa: BLE001
    async_playwright = None
    PlaywrightTimeoutError = RuntimeError

logger = get_logger(__name__)
settings = get_settings()


class CareerScraperService:
    """Scrape company career pages and extract jobs from ATS-backed endpoints."""

    @staticmethod
    def detect_ats_provider(url: str) -> str | None:
        lowered = url.lower()
        if "greenhouse.io" in lowered or "boards.greenhouse.io" in lowered:
            return "greenhouse"
        if "jobs.lever.co" in lowered or "lever.co" in lowered:
            return "lever"
        if "myworkdayjobs.com" in lowered or "workday" in lowered:
            return "workday"
        if "ashbyhq.com" in lowered:
            return "ashby"
        if "jobs.smartrecruiters.com" in lowered or "smartrecruiters.com" in lowered:
            return "smartrecruiters"
        return None

    @staticmethod
    def _normalize_text(value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(str(value).split()).strip()
        return cleaned or None

    @staticmethod
    def _parse_datetime(value: Any) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value
        candidate = str(value).strip()
        if not candidate:
            return None
        candidate = candidate.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(candidate)
        except ValueError:
            return None

    @staticmethod
    def _source_base_url(url: str) -> str:
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}"

    @staticmethod
    async def _fetch_html(url: str) -> tuple[str, str]:
        timeout = max(5, int(settings.CAREER_SCRAPER_HTTP_TIMEOUT_SECONDS))
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            response = await client.get(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                },
            )
            response.raise_for_status()
            return str(response.url), response.text

    @staticmethod
    def _load_url_targets(
        career_urls: list[str] | None = None,
        *,
        include_configured_defaults: bool = True,
    ) -> list[str]:
        urls: list[str] = []
        if career_urls:
            urls.extend([u.strip() for u in career_urls if u and u.strip()])
        if include_configured_defaults:
            urls.extend([u.strip() for u in settings.CAREER_PAGE_URLS if u and u.strip()])

        if include_configured_defaults:
            file_path = Path(settings.CAREER_PAGE_URLS_FILE)
            if file_path.exists():
                try:
                    for line in file_path.read_text(encoding="utf-8").splitlines():
                        candidate = line.lstrip("\ufeff").strip()
                        if not candidate or candidate.startswith("#"):
                            continue
                        urls.append(candidate)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("career_url_file_read_failed path=%s error=%s", file_path, exc)

        deduped: list[str] = []
        seen: set[str] = set()
        for url in urls:
            key = url.strip().lower()
            if key in seen:
                continue
            seen.add(key)
            deduped.append(url.strip())
        max_urls = max(1, int(settings.CAREER_SCRAPER_MAX_URLS_PER_RUN))
        return deduped[:max_urls]

    @staticmethod
    def _extract_jsonld_blocks(html: str) -> list[dict[str, Any]]:
        blocks: list[dict[str, Any]] = []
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
                if str(item.get("@type", "")).lower() == "jobposting":
                    blocks.append(item)
                graph = item.get("@graph")
                if isinstance(graph, list):
                    for node in graph:
                        if (
                            isinstance(node, dict)
                            and str(node.get("@type", "")).lower() == "jobposting"
                        ):
                            blocks.append(node)
        return blocks

    @staticmethod
    def _extract_jsonld_jobs(
        *,
        html: str,
        source_url: str,
        provider: str | None,
    ) -> list[dict[str, Any]]:
        rows = CareerScraperService._extract_jsonld_blocks(html)
        jobs: list[dict[str, Any]] = []
        source_name = f"CareerPage/{provider or 'generic'}"
        source_base_url = CareerScraperService._source_base_url(source_url)
        for row in rows:
            title = CareerScraperService._normalize_text(row.get("title"))
            url = CareerScraperService._normalize_text(row.get("url"))
            description = CareerScraperService._normalize_text(row.get("description"))
            if not title or not url or not description:
                continue

            organization = row.get("hiringOrganization") or {}
            company = CareerScraperService._normalize_text(
                organization.get("name") if isinstance(organization, dict) else str(organization)
            )
            if not company:
                company = "Company Career Portal"

            location = None
            job_location = row.get("jobLocation")
            if isinstance(job_location, list) and job_location:
                job_location = job_location[0]
            if isinstance(job_location, dict):
                address = job_location.get("address")
                if isinstance(address, dict):
                    loc_parts = [
                        CareerScraperService._normalize_text(address.get("addressLocality")),
                        CareerScraperService._normalize_text(address.get("addressRegion")),
                        CareerScraperService._normalize_text(address.get("addressCountry")),
                    ]
                    location = ", ".join([part for part in loc_parts if part]) or None

            jobs.append(
                {
                    "title": title,
                    "company": company,
                    "description": description,
                    "location": location,
                    "job_country": "India" if location and "india" in location.lower() else None,
                    "employment_type": CareerScraperService._normalize_text(row.get("employmentType")),
                    "salary_range": None,
                    "source": source_name,
                    "source_base_url": source_base_url,
                    "job_url": url,
                    "external_id": CareerScraperService._normalize_text(row.get("identifier")),
                    "posted_at": CareerScraperService._parse_datetime(row.get("datePosted")),
                    "search_keyword": None,
                    "search_location": "India",
                    "remote_allowed": bool(location and "remote" in location.lower()),
                    "hiring_locations": location or "",
                    "ats_platform": provider,
                }
            )
        return jobs

    @staticmethod
    def _extract_candidate_ats_links(html: str, base_url: str) -> list[str]:
        """
        Discover ATS board links from generic career pages.
        This boosts coverage when the provided URL is only a landing page.
        """
        hrefs = re.findall(r'href=["\']([^"\']+)["\']', html, flags=re.IGNORECASE)
        candidates: list[str] = []
        for href in hrefs:
            href = href.strip()
            if not href:
                continue
            absolute = urljoin(base_url, href)
            lowered = absolute.lower()
            if any(
                marker in lowered
                for marker in (
                    "boards.greenhouse.io",
                    "jobs.lever.co",
                    "myworkdayjobs.com",
                    "jobs.ashbyhq.com",
                    "jobs.smartrecruiters.com",
                )
            ):
                candidates.append(absolute)
        deduped: list[str] = []
        seen: set[str] = set()
        for url in candidates:
            key = url.strip().lower()
            if key in seen:
                continue
            seen.add(key)
            deduped.append(url)
        return deduped[:20]

    @staticmethod
    async def _load_page(url: str) -> tuple[str, str]:
        if async_playwright is None:
            raise RuntimeError("Playwright is not available in this environment.")

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=bool(settings.PLAYWRIGHT_HEADLESS))
            context = await browser.new_context()
            page = await context.new_page()
            try:
                await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=settings.CAREER_SCRAPER_TIMEOUT_MS,
                )
            except PlaywrightTimeoutError:
                logger.warning("career_scraper_page_timeout url=%s", url)
            final_url = page.url
            html = await page.content()
            await context.close()
            await browser.close()
            return final_url, html

    @staticmethod
    def _extract_greenhouse_board(url: str) -> str | None:
        parsed = urlparse(url)
        segments = [segment for segment in parsed.path.split("/") if segment]
        if not segments:
            return None
        return segments[0]

    @staticmethod
    def _extract_lever_company(url: str) -> str | None:
        parsed = urlparse(url)
        segments = [segment for segment in parsed.path.split("/") if segment]
        if not segments:
            return None
        return segments[0]

    @staticmethod
    def _extract_ashby_company(url: str) -> str | None:
        parsed = urlparse(url)
        segments = [segment for segment in parsed.path.split("/") if segment]
        if not segments:
            return None
        return segments[0]

    @staticmethod
    def _extract_smartrecruiters_company(url: str) -> str | None:
        parsed = urlparse(url)
        segments = [segment for segment in parsed.path.split("/") if segment]
        if not segments:
            return None
        return segments[0]

    @staticmethod
    async def _fetch_greenhouse_jobs(base_url: str) -> list[dict[str, Any]]:
        board = CareerScraperService._extract_greenhouse_board(base_url)
        if not board:
            return []
        api_url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true"
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(api_url)
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("greenhouse_jobs_fetch_failed board=%s error=%s", board, exc)
            return []

        jobs: list[dict[str, Any]] = []
        source_name = "CareerPage/greenhouse"
        source_base_url = "https://boards.greenhouse.io"
        for item in payload.get("jobs", []):
            title = CareerScraperService._normalize_text(item.get("title"))
            description = CareerScraperService._normalize_text(item.get("content")) or title
            job_url = CareerScraperService._normalize_text(item.get("absolute_url"))
            if not title or not job_url or not description:
                continue
            location = CareerScraperService._normalize_text((item.get("location") or {}).get("name"))
            jobs.append(
                {
                    "title": title,
                    "company": board,
                    "description": description,
                    "location": location,
                    "job_country": "India" if location and "india" in location.lower() else None,
                    "employment_type": None,
                    "salary_range": None,
                    "source": source_name,
                    "source_base_url": source_base_url,
                    "job_url": job_url,
                    "external_id": str(item.get("id")) if item.get("id") else None,
                    "posted_at": CareerScraperService._parse_datetime(item.get("updated_at")),
                    "search_keyword": None,
                    "search_location": "India",
                    "remote_allowed": bool(location and "remote" in location.lower()),
                    "hiring_locations": location or "",
                    "ats_platform": "greenhouse",
                }
            )
        return jobs

    @staticmethod
    async def _fetch_lever_jobs(base_url: str) -> list[dict[str, Any]]:
        company = CareerScraperService._extract_lever_company(base_url)
        if not company:
            return []
        api_url = f"https://api.lever.co/v0/postings/{company}?mode=json"
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(api_url)
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("lever_jobs_fetch_failed company=%s error=%s", company, exc)
            return []

        jobs: list[dict[str, Any]] = []
        for item in payload:
            title = CareerScraperService._normalize_text(item.get("text"))
            job_url = CareerScraperService._normalize_text(item.get("hostedUrl"))
            description = CareerScraperService._normalize_text(
                item.get("descriptionPlain") or item.get("description")
            )
            if not title or not job_url or not description:
                continue
            categories = item.get("categories") or {}
            location = CareerScraperService._normalize_text(categories.get("location"))
            jobs.append(
                {
                    "title": title,
                    "company": company,
                    "description": description,
                    "location": location,
                    "job_country": "India" if location and "india" in location.lower() else None,
                    "employment_type": CareerScraperService._normalize_text(categories.get("commitment")),
                    "salary_range": None,
                    "source": "CareerPage/lever",
                    "source_base_url": "https://jobs.lever.co",
                    "job_url": job_url,
                    "external_id": CareerScraperService._normalize_text(item.get("id")),
                    "posted_at": CareerScraperService._parse_datetime(item.get("createdAt")),
                    "search_keyword": None,
                    "search_location": "India",
                    "remote_allowed": bool(location and "remote" in location.lower()),
                    "hiring_locations": location or "",
                    "ats_platform": "lever",
                }
            )
        return jobs

    @staticmethod
    async def _fetch_workday_jobs(base_url: str) -> list[dict[str, Any]]:
        parsed = urlparse(base_url)
        segments = [segment for segment in parsed.path.split("/") if segment]
        site = None
        if len(segments) >= 2 and "-" in segments[0]:
            site = segments[1]
        elif segments:
            site = segments[0]
        if not site:
            return []

        api_url = f"{parsed.scheme}://{parsed.netloc}/wday/cxs/{site}/{site}/jobs"
        payload = {"limit": 100, "offset": 0, "searchText": ""}
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.post(api_url, json=payload)
                response.raise_for_status()
                body = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("workday_jobs_fetch_failed site=%s error=%s", site, exc)
            return []

        jobs: list[dict[str, Any]] = []
        for item in body.get("jobPostings", []):
            title = CareerScraperService._normalize_text(item.get("title"))
            external_path = CareerScraperService._normalize_text(item.get("externalPath"))
            description = CareerScraperService._normalize_text(item.get("bulletFields") or title)
            if not title or not external_path or not description:
                continue
            location = CareerScraperService._normalize_text(item.get("locationsText"))
            jobs.append(
                {
                    "title": title,
                    "company": site,
                    "description": description,
                    "location": location,
                    "job_country": "India" if location and "india" in location.lower() else None,
                    "employment_type": None,
                    "salary_range": None,
                    "source": "CareerPage/workday",
                    "source_base_url": f"{parsed.scheme}://{parsed.netloc}",
                    "job_url": f"{parsed.scheme}://{parsed.netloc}{external_path}",
                    "external_id": CareerScraperService._normalize_text(item.get("bulletFields")),
                    "posted_at": CareerScraperService._parse_datetime(item.get("postedOn")),
                    "search_keyword": None,
                    "search_location": "India",
                    "remote_allowed": bool(location and "remote" in location.lower()),
                    "hiring_locations": location or "",
                    "ats_platform": "workday",
                }
            )
        return jobs

    @staticmethod
    async def _fetch_ashby_jobs(base_url: str) -> list[dict[str, Any]]:
        org = CareerScraperService._extract_ashby_company(base_url)
        if not org:
            return []

        api_url = "https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobBoardWithTeams"
        query = """
            query ApiJobBoardWithTeams($organizationHostedJobsPageName: String!) {
              jobBoard: jobBoardWithTeams(
                organizationHostedJobsPageName: $organizationHostedJobsPageName
              ) {
                jobPostings {
                  id
                  title
                  locationName
                  employmentType
                  descriptionPlain
                  applyUrl
                  publishedDate
                }
              }
            }
        """
        variables = {"organizationHostedJobsPageName": org}
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.post(
                    api_url,
                    json={"operationName": "ApiJobBoardWithTeams", "query": query, "variables": variables},
                )
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("ashby_jobs_fetch_failed org=%s error=%s", org, exc)
            return []

        jobs: list[dict[str, Any]] = []
        posting_list = (((payload.get("data") or {}).get("jobBoard") or {}).get("jobPostings") or [])
        for item in posting_list:
            title = CareerScraperService._normalize_text(item.get("title"))
            job_url = CareerScraperService._normalize_text(item.get("applyUrl"))
            description = CareerScraperService._normalize_text(item.get("descriptionPlain")) or title
            if not title or not job_url or not description:
                continue
            location = CareerScraperService._normalize_text(item.get("locationName"))
            jobs.append(
                {
                    "title": title,
                    "company": org,
                    "description": description,
                    "location": location,
                    "job_country": "India" if location and "india" in location.lower() else None,
                    "employment_type": CareerScraperService._normalize_text(item.get("employmentType")),
                    "salary_range": None,
                    "source": "CareerPage/ashby",
                    "source_base_url": "https://jobs.ashbyhq.com",
                    "job_url": job_url,
                    "external_id": CareerScraperService._normalize_text(item.get("id")),
                    "posted_at": CareerScraperService._parse_datetime(item.get("publishedDate")),
                    "search_keyword": None,
                    "search_location": "India",
                    "remote_allowed": bool(location and "remote" in location.lower()),
                    "hiring_locations": location or "",
                    "ats_platform": "ashby",
                }
            )
        return jobs

    @staticmethod
    async def _fetch_smartrecruiters_jobs(base_url: str) -> list[dict[str, Any]]:
        company = CareerScraperService._extract_smartrecruiters_company(base_url)
        if not company:
            return []

        api_url = f"https://api.smartrecruiters.com/v1/companies/{company}/postings"
        params = {"limit": 100}
        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(api_url, params=params)
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("smartrecruiters_jobs_fetch_failed company=%s error=%s", company, exc)
            return []

        jobs: list[dict[str, Any]] = []
        for item in payload.get("content", []) or []:
            title = CareerScraperService._normalize_text(item.get("name"))
            ref = CareerScraperService._normalize_text(item.get("ref"))
            job_url = f"https://jobs.smartrecruiters.com/{company}/{ref}" if ref else None
            description = CareerScraperService._normalize_text(item.get("jobAd", {}).get("title")) or title
            if not title or not job_url or not description:
                continue
            location_obj = item.get("location") or {}
            location_parts = [
                CareerScraperService._normalize_text(location_obj.get("city")),
                CareerScraperService._normalize_text(location_obj.get("country")),
            ]
            location = ", ".join([part for part in location_parts if part]) or None
            jobs.append(
                {
                    "title": title,
                    "company": company,
                    "description": description,
                    "location": location,
                    "job_country": "India" if location and "india" in location.lower() else None,
                    "employment_type": CareerScraperService._normalize_text(item.get("typeOfEmployment")),
                    "salary_range": None,
                    "source": "CareerPage/smartrecruiters",
                    "source_base_url": "https://jobs.smartrecruiters.com",
                    "job_url": job_url,
                    "external_id": CareerScraperService._normalize_text(item.get("id")),
                    "posted_at": CareerScraperService._parse_datetime(item.get("releasedDate")),
                    "search_keyword": None,
                    "search_location": "India",
                    "remote_allowed": bool(location and "remote" in location.lower()),
                    "hiring_locations": location or "",
                    "ats_platform": "smartrecruiters",
                }
            )
        return jobs

    @staticmethod
    async def scrape_career_page(url: str) -> dict[str, Any]:
        initial_provider = CareerScraperService.detect_ats_provider(url)
        final_url = url
        provider = initial_provider
        jobs: list[dict[str, Any]] = []
        if provider == "greenhouse":
            jobs = await CareerScraperService._fetch_greenhouse_jobs(final_url or url)
        elif provider == "lever":
            jobs = await CareerScraperService._fetch_lever_jobs(final_url or url)
        elif provider == "workday":
            jobs = await CareerScraperService._fetch_workday_jobs(final_url or url)
        elif provider == "ashby":
            jobs = await CareerScraperService._fetch_ashby_jobs(final_url or url)
        elif provider == "smartrecruiters":
            jobs = await CareerScraperService._fetch_smartrecruiters_jobs(final_url or url)

        html = ""
        if not jobs:
            try:
                final_url, html = await CareerScraperService._fetch_html(url)
                provider = CareerScraperService.detect_ats_provider(final_url or url) or provider
            except Exception as exc:  # noqa: BLE001
                logger.warning("career_page_http_fetch_failed url=%s error=%s", url, exc)

        if not jobs and html:
            jobs = CareerScraperService._extract_jsonld_jobs(
                html=html,
                source_url=final_url or url,
                provider=provider,
            )
            if not jobs and settings.CAREER_SCRAPER_DISCOVER_ATS_LINKS:
                ats_links = CareerScraperService._extract_candidate_ats_links(
                    html,
                    final_url or url,
                )
                for discovered_url in ats_links:
                    discovered_provider = CareerScraperService.detect_ats_provider(discovered_url)
                    try:
                        if discovered_provider == "greenhouse":
                            discovered_jobs = await CareerScraperService._fetch_greenhouse_jobs(
                                discovered_url
                            )
                        elif discovered_provider == "lever":
                            discovered_jobs = await CareerScraperService._fetch_lever_jobs(
                                discovered_url
                            )
                        elif discovered_provider == "workday":
                            discovered_jobs = await CareerScraperService._fetch_workday_jobs(
                                discovered_url
                            )
                        elif discovered_provider == "ashby":
                            discovered_jobs = await CareerScraperService._fetch_ashby_jobs(
                                discovered_url
                            )
                        elif discovered_provider == "smartrecruiters":
                            discovered_jobs = await CareerScraperService._fetch_smartrecruiters_jobs(
                                discovered_url
                            )
                        else:
                            discovered_jobs = []
                        if discovered_jobs:
                            jobs.extend(discovered_jobs)
                    except Exception as exc:  # noqa: BLE001
                        logger.warning(
                            "career_page_discovered_ats_fetch_failed discovered_url=%s error=%s",
                            discovered_url,
                            exc,
                        )

        # Optional heavy fallback for dynamic pages.
        if (
            not jobs
            and settings.CAREER_SCRAPER_USE_PLAYWRIGHT_FALLBACK
            and async_playwright is not None
        ):
            try:
                final_url, html = await CareerScraperService._load_page(url)
                provider = CareerScraperService.detect_ats_provider(final_url or url) or provider
                if provider == "greenhouse":
                    jobs = await CareerScraperService._fetch_greenhouse_jobs(final_url or url)
                elif provider == "lever":
                    jobs = await CareerScraperService._fetch_lever_jobs(final_url or url)
                elif provider == "workday":
                    jobs = await CareerScraperService._fetch_workday_jobs(final_url or url)
                elif provider == "ashby":
                    jobs = await CareerScraperService._fetch_ashby_jobs(final_url or url)
                elif provider == "smartrecruiters":
                    jobs = await CareerScraperService._fetch_smartrecruiters_jobs(final_url or url)
                if not jobs and html:
                    jobs = CareerScraperService._extract_jsonld_jobs(
                        html=html,
                        source_url=final_url or url,
                        provider=provider,
                    )
            except Exception as exc:  # noqa: BLE001
                logger.warning("career_page_playwright_fallback_failed url=%s error=%s", url, exc)

        logger.info(
            "career_page_scrape_completed url=%s provider=%s jobs=%s",
            url,
            provider,
            len(jobs),
        )
        return {
            "career_url": url,
            "final_url": final_url,
            "provider": provider,
            "jobs": jobs,
        }

    @staticmethod
    async def scrape_career_pages(
        career_urls: list[str] | None = None,
        *,
        max_urls: int | None = None,
    ) -> dict[str, Any]:
        urls = CareerScraperService._load_url_targets(
            career_urls,
            include_configured_defaults=career_urls is None,
        )
        if max_urls is not None:
            urls = urls[: max(1, int(max_urls))]
        if not urls:
            return {
                "status": "completed",
                "career_pages": 0,
                "jobs_found": 0,
                "providers": {},
                "jobs": [],
            }

        providers: dict[str, int] = {}
        jobs: list[dict[str, Any]] = []
        failures = 0
        concurrency = max(1, int(settings.CAREER_SCRAPER_CONCURRENCY))
        semaphore = asyncio.Semaphore(concurrency)

        async def _scrape_one(url: str) -> dict[str, Any]:
            async with semaphore:
                try:
                    return await CareerScraperService.scrape_career_page(url)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("career_page_scrape_failed url=%s error=%s", url, exc)
                    return {
                        "career_url": url,
                        "final_url": url,
                        "provider": "error",
                        "jobs": [],
                        "error": str(exc),
                    }

        results = await asyncio.gather(*[_scrape_one(url) for url in urls])
        for result in results:
            provider = result.get("provider") or "generic"
            providers[provider] = providers.get(provider, 0) + 1
            if result.get("error"):
                failures += 1
            jobs.extend(result.get("jobs", []))

        # Deduplicate across all pages by final job URL.
        deduped_jobs: list[dict[str, Any]] = []
        seen_urls: set[str] = set()
        for item in jobs:
            job_url = CareerScraperService._normalize_text(item.get("job_url"))
            if not job_url:
                continue
            key = job_url.lower().strip()
            if key in seen_urls:
                continue
            seen_urls.add(key)
            deduped_jobs.append(item)

        return {
            "status": "completed",
            "career_pages": len(urls),
            "jobs_found": len(deduped_jobs),
            "failures": failures,
            "concurrency": concurrency,
            "providers": providers,
            "jobs": deduped_jobs,
        }

    @staticmethod
    async def scrape_and_ingest(
        session,
        career_urls: list[str] | None = None,
        *,
        max_urls: int | None = None,
    ) -> dict[str, Any]:
        scrape_summary = await CareerScraperService.scrape_career_pages(
            career_urls,
            max_urls=max_urls,
        )
        from app.services.job_ingestion_service import JobIngestionService

        ingest_summary = await JobIngestionService.ingest_normalized_jobs(
            session,
            scrape_summary.get("jobs", []),
        )
        return {
            "status": "completed",
            "scrape": {
                key: value
                for key, value in scrape_summary.items()
                if key != "jobs"
            },
            "ingestion": ingest_summary,
        }

    @staticmethod
    async def scrape_and_ingest_chunked(
        session,
        *,
        max_urls: int | None = None,
        chunk_size: int = 80,
    ) -> dict[str, Any]:
        """
        Chunked pipeline for high-volume career URL catalogs.
        Prevents single very-large requests from overloading memory/timeouts.
        """
        urls = CareerScraperService._load_url_targets(
            None,
            include_configured_defaults=True,
        )
        if max_urls is not None:
            urls = urls[: max(1, int(max_urls))]
        if not urls:
            return {
                "status": "completed",
                "total_urls": 0,
                "chunk_size": max(1, int(chunk_size)),
                "chunks": [],
                "totals": {
                    "career_pages": 0,
                    "jobs_found": 0,
                    "inserted": 0,
                    "duplicates": 0,
                    "filtered_out": 0,
                    "failed": 0,
                },
            }

        size = max(1, int(chunk_size))
        chunks: list[dict[str, Any]] = []
        totals = {
            "career_pages": 0,
            "jobs_found": 0,
            "inserted": 0,
            "duplicates": 0,
            "filtered_out": 0,
            "failed": 0,
        }
        total_chunks = (len(urls) + size - 1) // size
        for idx in range(total_chunks):
            start = idx * size
            end = min(start + size, len(urls))
            subset = urls[start:end]
            try:
                chunk_summary = await CareerScraperService.scrape_and_ingest(
                    session,
                    career_urls=subset,
                    max_urls=len(subset),
                )
                scrape_part = chunk_summary.get("scrape", {})
                ingest_part = chunk_summary.get("ingestion", {})
                totals["career_pages"] += int(scrape_part.get("career_pages", 0) or 0)
                totals["jobs_found"] += int(scrape_part.get("jobs_found", 0) or 0)
                totals["inserted"] += int(ingest_part.get("inserted", 0) or 0)
                totals["duplicates"] += int(ingest_part.get("duplicates", 0) or 0)
                totals["filtered_out"] += int(ingest_part.get("filtered_out", 0) or 0)
                totals["failed"] += int(ingest_part.get("failed", 0) or 0)
                chunks.append(
                    {
                        "chunk_index": idx + 1,
                        "chunk_size": len(subset),
                        "status": "completed",
                        "scrape": scrape_part,
                        "ingestion": ingest_part,
                    }
                )
            except Exception as exc:  # noqa: BLE001
                logger.exception(
                    "career_chunk_ingestion_failed chunk=%s/%s size=%s error=%s",
                    idx + 1,
                    total_chunks,
                    len(subset),
                    exc,
                )
                totals["failed"] += len(subset)
                chunks.append(
                    {
                        "chunk_index": idx + 1,
                        "chunk_size": len(subset),
                        "status": "failed",
                        "error": str(exc),
                    }
                )

        return {
            "status": "completed",
            "total_urls": len(urls),
            "chunk_size": size,
            "chunks": chunks,
            "totals": totals,
        }
