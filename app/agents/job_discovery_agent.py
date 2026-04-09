"""
Autonomous multi-source job discovery agent.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote_plus, urljoin
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.automation.ats_detector import AutoApplyPlatformDetector
from app.core.logging import get_logger
from app.models import Resume, User
from app.schemas.job import JobIngestRequest
from app.scrapers.generic_scraper import GenericJobScraper
from app.services.india_job_intelligence import IndiaJobIntelligence
from app.services.job_ingestion_service import JobIngestionService
from app.services.matching_service import MatchingService
from app.services.quota_service import QuotaAction, QuotaService

logger = get_logger(__name__)


@dataclass(slots=True)
class DiscoverySource:
    name: str
    search_url: str
    base_url: str
    selectors: dict[str, str]
    pagination_type: str = "offset"


class JobDiscoveryAgent:
    """Discover, enrich, and ingest jobs across multiple sources."""

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def _normalize_experience(experience_level: str | None) -> str:
        if not experience_level:
            return ""
        level = experience_level.strip().lower()
        if level in {"entry", "junior", "fresher"}:
            return "entry level"
        if level in {"senior", "lead", "staff"}:
            return "senior"
        return level

    @staticmethod
    def _build_sources(
        keyword: str,
        location: str,
        experience_level: str | None,
        remote_preference: bool | None,
    ) -> list[DiscoverySource]:
        exp_term = JobDiscoveryAgent._normalize_experience(experience_level)
        remote_term = "remote" if remote_preference else ""
        india_location = location.strip() if location else "India"
        query = " ".join(
            part for part in [keyword.strip(), exp_term, remote_term, india_location] if part
        ).strip()
        query_q = quote_plus(query)
        location_q = quote_plus(india_location)

        return [
            DiscoverySource(
                name="LinkedIn India",
                search_url=f"https://www.linkedin.com/jobs/search?keywords={query_q}&location={location_q}%2C%20India",
                base_url="https://www.linkedin.com/jobs",
                selectors={
                    "listing": "ul.jobs-search__results-list li, div.base-search-card",
                    "title": "h3.base-search-card__title, h3",
                    "company": "h4.base-search-card__subtitle a, h4.base-search-card__subtitle",
                    "location": "span.job-search-card__location",
                    "description": "p.job-search-card__snippet, div.base-search-card__metadata",
                    "link": "a.base-card__full-link, a.base-card__link",
                },
            ),
            DiscoverySource(
                name="Naukri",
                search_url=f"https://www.naukri.com/{query_q}-jobs-in-{location_q}",
                base_url="https://www.naukri.com",
                selectors={
                    "listing": "div.srp-jobtuple-wrapper, article.jobTuple, div.cust-job-tuple",
                    "title": "a.title, a.title span",
                    "company": "a.comp-name, span.comp-dtls-wrap a",
                    "location": "span.locWdth, span.loc-wrap",
                    "description": "span.job-desc, div.job-description",
                    "link": "a.title",
                },
            ),
            DiscoverySource(
                name="Indeed India",
                search_url=f"https://in.indeed.com/jobs?q={query_q}&l={location_q}%2C%20India",
                base_url="https://in.indeed.com",
                selectors={
                    "listing": "div.job_seen_beacon, a.tapItem",
                    "title": "h2.jobTitle span, h2.jobTitle, a.jcs-JobTitle span",
                    "company": "span.companyName",
                    "location": "div.companyLocation",
                    "description": "div.job-snippet",
                    "link": "h2.jobTitle a, a.jcs-JobTitle, a.tapItem",
                },
            ),
            DiscoverySource(
                name="Internshala",
                search_url=f"https://internshala.com/jobs/keywords-{query_q}",
                base_url="https://internshala.com",
                selectors={
                    "listing": "div.individual_internship, div.internship_meta",
                    "title": "h3.heading_4_5.profile",
                    "company": "p.company_name, div.company",
                    "location": "a.location_link, span.location_name",
                    "description": "div.internship_details, div.other_detail_item",
                    "link": "a.view_detail_button, a[href*='/internship/detail/']",
                },
            ),
            DiscoverySource(
                name="Lever ATS",
                search_url=f"https://jobs.lever.co/search?query={query_q}&location={location_q}%2C%20India",
                base_url="https://jobs.lever.co",
                selectors={
                    "listing": "div.posting, div.posting-item",
                    "title": "h5, a.posting-title h5",
                    "company": "a.main-header-logo, h4",
                    "location": "span.sort-by-location, span.location",
                    "description": "div.posting-categories, div.description",
                    "link": "a.posting-title, a",
                },
            ),
            DiscoverySource(
                name="Greenhouse ATS",
                search_url=f"https://boards.greenhouse.io/?query={query_q}&location={location_q}%2C%20India",
                base_url="https://boards.greenhouse.io",
                selectors={
                    "listing": "div.opening, div.position, div.posting",
                    "title": "a, h5, h3",
                    "company": "div.company-name, span.company, h4",
                    "location": "span.location, div.location",
                    "description": "div.metadata, div.description",
                    "link": "a[href*='greenhouse'], a",
                },
            ),
            DiscoverySource(
                name="Workday ATS",
                search_url=f"https://www.myworkdayjobs.com/en-US/recruiting?query={query_q}&location={location_q}%2C%20India",
                base_url="https://www.myworkdayjobs.com",
                selectors={
                    "listing": "li.css-1q2dra3, div[data-automation-id='job-card']",
                    "title": "a[data-automation-id='jobTitle'], h3",
                    "company": "span[data-automation-id='companyName'], h4",
                    "location": "div[data-automation-id='locations'], span",
                    "description": "div[data-automation-id='jobPostingDescription'], p",
                    "link": "a[data-automation-id='jobTitle'], a",
                },
            ),
            DiscoverySource(
                name="Ashby ATS",
                search_url=f"https://jobs.ashbyhq.com/?q={query_q}%20{location_q}%20India",
                base_url="https://jobs.ashbyhq.com",
                selectors={
                    "listing": "a[href*='/job/'], div.job-posting",
                    "title": "h3, h4",
                    "company": "span.company-name, div.company",
                    "location": "span.location, div.location",
                    "description": "p.description, div.summary",
                    "link": "a[href*='/job/'], a",
                },
            ),
            DiscoverySource(
                name="SmartRecruiters",
                search_url=f"https://jobs.smartrecruiters.com/search?query={query_q}&location={location_q}%2C%20India",
                base_url="https://jobs.smartrecruiters.com",
                selectors={
                    "listing": "li.opening-job, div.opening-job",
                    "title": "a.job-title, h4",
                    "company": "span.company-name, h5",
                    "location": "span.job-location, div.location",
                    "description": "p.job-description, div.description",
                    "link": "a.job-title, a",
                },
            ),
        ]

    @staticmethod
    def _normalize_text(value: Any) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(str(value).split())
        return cleaned or None

    @staticmethod
    def _ensure_description(title: str, company: str, description: str | None, source_name: str) -> str:
        if description and len(description) >= 20:
            return description
        return (
            f"Discovered {title} at {company} via {source_name}. "
            "Open the source listing for full role details."
        )

    @staticmethod
    def _normalize_job_url(source_base_url: str, raw_url: str | None) -> str | None:
        if not raw_url:
            return None
        absolute = urljoin(source_base_url, raw_url)
        return JobIngestionService._normalize_url(absolute)

    async def _get_active_resume(self, user_id: UUID) -> Resume | None:
        from sqlalchemy import select

        query = (
            select(Resume)
            .where(
                Resume.user_id == user_id,
                Resume.is_active.is_(True),
            )
            .order_by(Resume.updated_at.desc())
        )
        return (await self.session.execute(query)).scalars().first()

    async def _get_user(self, user_id: UUID) -> User | None:
        return await self.session.get(User, user_id)

    async def discover(
        self,
        *,
        user_id: UUID,
        keyword: str,
        location: str,
        experience_level: str | None = None,
        remote_preference: bool | None = None,
    ) -> dict[str, Any]:
        """Run discovery across all configured sources and ingest normalized jobs."""
        user = await self._get_user(user_id)
        if user is None:
            return {
                "status": "failed",
                "reason": "user_not_found",
                "total_discovered": 0,
                "total_created": 0,
                "total_duplicates": 0,
                "total_failed": 0,
                "sources": [],
            }
        await QuotaService.reset_quotas_if_due(self.session, user, commit=True)
        consumed = await QuotaService.consume_quota(
            session=self.session,
            user=user,
            action=QuotaAction.DISCOVERY,
            amount=1,
            commit=True,
        )
        if not consumed:
            return {
                "status": "skipped",
                "reason": "discovery_quota_exceeded",
                "total_discovered": 0,
                "total_created": 0,
                "total_duplicates": 0,
                "total_failed": 0,
                "sources": [],
            }

        sources = self._build_sources(keyword, location, experience_level, remote_preference)
        resume = await self._get_active_resume(user_id)
        resume_text = resume.raw_text if resume else ""

        seen_urls: set[str] = set()
        created = 0
        duplicates = 0
        failed = 0
        discovered = 0
        per_source: list[dict[str, Any]] = []

        for source in sources:
            source_stats = {
                "source_name": source.name,
                "discovered": 0,
                "created": 0,
                "duplicates": 0,
                "failed": 0,
            }
            scraper = GenericJobScraper(
                base_url=source.search_url,
                name=source.name,
                selectors=source.selectors,
                pagination_type=source.pagination_type,
            )
            try:
                raw_jobs = await scraper.scrape(page=1)
            except Exception as exc:  # noqa: BLE001
                logger.warning("discovery_source_scrape_error source=%s error=%s", source.name, exc)
                raw_jobs = []
            finally:
                await scraper.close()

            source_stats["discovered"] = len(raw_jobs)
            discovered += len(raw_jobs)

            for raw in raw_jobs:
                try:
                    title = self._normalize_text(raw.get("title"))
                    company = self._normalize_text(raw.get("company"))
                    job_url = self._normalize_job_url(source.base_url, raw.get("job_url"))
                    if not title or not company or not job_url:
                        failed += 1
                        source_stats["failed"] += 1
                        continue

                    if job_url in seen_urls:
                        duplicates += 1
                        source_stats["duplicates"] += 1
                        continue
                    seen_urls.add(job_url)

                    description = self._normalize_text(raw.get("description"))
                    description = self._ensure_description(title, company, description, source.name)
                    skill_match_score = MatchingService.calculate_skill_match_score(resume_text, description)
                    location_text = self._normalize_text(raw.get("location"))
                    location_info = IndiaJobIntelligence.parse_location(location_text, description)
                    if not location_info.is_india_focused:
                        source_stats["failed"] += 1
                        failed += 1
                        continue
                    experience_info = IndiaJobIntelligence.classify_experience(title, description)
                    salary_min_inr, salary_max_inr = IndiaJobIntelligence.normalize_salary_to_inr(
                        self._normalize_text(raw.get("salary_range"))
                    )
                    quality = IndiaJobIntelligence.evaluate_quality(
                        job_url=job_url,
                        company=company,
                        description=description,
                        posted_at=raw.get("posted_at"),
                        salary_range=self._normalize_text(raw.get("salary_range")),
                    )
                    if not quality.is_allowed:
                        source_stats["failed"] += 1
                        failed += 1
                        continue
                    company_reputation_score = IndiaJobIntelligence.company_reputation_score(
                        company=company,
                        job_url=job_url,
                        is_verified_job=quality.is_verified_job,
                    )
                    ats_platform = AutoApplyPlatformDetector.detect_platform(job_url, source.name)

                    payload = JobIngestRequest(
                        source_name=source.name,
                        source_base_url=source.base_url,
                        title=title,
                        company=company,
                        location=location_text,
                        description=description,
                        job_url=job_url,
                        employment_type=self._normalize_text(raw.get("employment_type")),
                        salary_range=self._normalize_text(raw.get("salary_range")),
                        salary_min_inr=salary_min_inr,
                        salary_max_inr=salary_max_inr,
                        posted_at=raw.get("posted_at"),
                        search_keyword=keyword,
                        search_location=location,
                        job_country=location_info.country,
                        job_city=location_info.city,
                        experience_min=experience_info.experience_min,
                        experience_max=experience_info.experience_max,
                        is_internship=experience_info.is_internship,
                        is_fresher_friendly=experience_info.is_fresher_friendly,
                        is_verified_job=quality.is_verified_job,
                        is_verified_company=quality.is_verified_job,
                        is_india_focused=location_info.is_india_focused,
                        is_india_job=location_info.is_india_focused,
                        ats_platform=ats_platform,
                        company_reputation_score=company_reputation_score,
                        discovered_at=datetime.now(timezone.utc),
                        skill_match_score=skill_match_score,
                    )
                    _, is_created = await JobIngestionService.ingest_job(self.session, payload)
                    if is_created:
                        created += 1
                        source_stats["created"] += 1
                    else:
                        duplicates += 1
                        source_stats["duplicates"] += 1
                except Exception as exc:  # noqa: BLE001
                    failed += 1
                    source_stats["failed"] += 1
                    logger.warning("discovery_ingest_error source=%s error=%s", source.name, exc)

            per_source.append(source_stats)
            logger.info(
                "job_discovery_source_summary source=%s discovered=%s created=%s duplicates=%s failed=%s",
                source_stats["source_name"],
                source_stats["discovered"],
                source_stats["created"],
                source_stats["duplicates"],
                source_stats["failed"],
            )

        return {
            "status": "completed",
            "keyword": keyword,
            "location": location,
            "experience_level": experience_level,
            "remote_preference": remote_preference,
            "total_discovered": discovered,
            "total_created": created,
            "total_duplicates": duplicates,
            "total_failed": failed,
            "sources": per_source,
        }
