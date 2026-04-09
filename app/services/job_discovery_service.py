"""
Job discovery orchestration across multiple scraping agents.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from app.agents import BaseAgent, get_all_agents
from app.automation.ats_detector import AutoApplyPlatformDetector
from app.core.database import db, init_db
from app.core.logging import get_logger
from app.schemas.job import JobIngestRequest
from app.services.india_job_intelligence import IndiaJobIntelligence
from app.services.job_ingestion_service import JobIngestionService

logger = get_logger(__name__)


def _coerce_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        normalized = value.replace("Z", "+00:00")
        try:
            parsed = datetime.fromisoformat(normalized)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=timezone.utc)
            return parsed
        except ValueError:
            return None
    return None


def _build_ingest_payload(
    agent: BaseAgent,
    raw_job: dict[str, Any],
    keyword: str,
    location: str,
) -> JobIngestRequest | None:
    source_name_raw = BaseAgent.clean_text(raw_job.get("source_name")) or agent.name
    source_name = {
        "LinkedIn": "LinkedIn India",
        "Indeed": "Indeed India",
    }.get(source_name_raw, source_name_raw)

    title = BaseAgent.clean_text(raw_job.get("title"))
    company = BaseAgent.clean_text(raw_job.get("company"))
    job_url = BaseAgent.clean_text(raw_job.get("job_url"))

    if not title or not company or not job_url:
        return None

    description = BaseAgent.clean_text(raw_job.get("description"))
    if not description or len(description) < 20:
        description = agent.fallback_description(title, company)
    location_text = BaseAgent.clean_text(raw_job.get("location"))
    location_info = IndiaJobIntelligence.parse_location(location_text, description)
    if not location_info.is_india_focused:
        return None

    posted_at = _coerce_datetime(raw_job.get("posted_at"))
    discovered_at = datetime.now(timezone.utc)
    experience_info = IndiaJobIntelligence.classify_experience(title, description)
    salary_range = BaseAgent.clean_text(raw_job.get("salary_range"))
    salary_min_inr, salary_max_inr = IndiaJobIntelligence.normalize_salary_to_inr(salary_range)
    quality_info = IndiaJobIntelligence.evaluate_quality(
        job_url=job_url,
        company=company,
        description=description,
        posted_at=posted_at,
        salary_range=salary_range,
    )
    if not quality_info.is_allowed:
        return None
    company_reputation_score = IndiaJobIntelligence.company_reputation_score(
        company=company,
        job_url=job_url,
        is_verified_job=quality_info.is_verified_job,
    )
    ats_platform = AutoApplyPlatformDetector.detect_platform(job_url, source_name)

    try:
        return JobIngestRequest(
            source_name=source_name,
            source_base_url=BaseAgent.clean_text(raw_job.get("source_base_url")) or agent.base_url,
            title=title,
            company=company,
            location=location_text,
            description=description,
            job_url=job_url,
            employment_type=BaseAgent.clean_text(raw_job.get("employment_type")),
            salary_range=salary_range,
            salary_min_inr=salary_min_inr,
            salary_max_inr=salary_max_inr,
            posted_at=posted_at,
            search_keyword=keyword,
            search_location=location,
            job_country=location_info.country,
            job_city=location_info.city,
            experience_min=experience_info.experience_min,
            experience_max=experience_info.experience_max,
            is_internship=experience_info.is_internship,
            is_fresher_friendly=experience_info.is_fresher_friendly,
            is_verified_job=quality_info.is_verified_job,
            is_verified_company=quality_info.is_verified_job,
            is_india_focused=location_info.is_india_focused,
            is_india_job=location_info.is_india_focused,
            ats_platform=ats_platform,
            company_reputation_score=company_reputation_score,
            discovered_at=discovered_at,
        )
    except ValidationError:
        return None


async def discover_jobs(keyword: str, location: str) -> dict[str, Any]:
    """
    Discover jobs with all registered agents and ingest into database.
    Agents run sequentially for now (safe default); can be parallelized later.
    """
    if db.session_maker is None:
        await init_db()

    agents = get_all_agents()
    run_result: dict[str, Any] = {
        "keyword": keyword,
        "location": location,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "agents": [],
        "total_scraped": 0,
        "total_created": 0,
        "total_duplicates": 0,
        "total_failed": 0,
    }

    async for session in db.get_session():
        for agent in agents:
            agent_result = {
                "agent": agent.name,
                "scraped": 0,
                "created": 0,
                "duplicates": 0,
                "failed": 0,
                "status": "completed",
            }
            try:
                scraped = await agent.search_jobs(keyword=keyword, location=location)
                agent_result["scraped"] = len(scraped)

                for raw_job in scraped:
                    payload = _build_ingest_payload(agent, raw_job, keyword, location)
                    if payload is None:
                        agent_result["failed"] += 1
                        continue

                    try:
                        _, created = await JobIngestionService.ingest_job(session, payload)
                        if created:
                            agent_result["created"] += 1
                        else:
                            agent_result["duplicates"] += 1
                    except Exception as exc:  # noqa: BLE001
                        agent_result["failed"] += 1
                        logger.warning(
                            "discovery_ingest_failed agent=%s keyword=%s location=%s error=%s",
                            agent.name,
                            keyword,
                            location,
                            exc,
                        )
            except Exception as exc:  # noqa: BLE001
                agent_result["status"] = "failed"
                agent_result["error"] = str(exc)
                logger.warning(
                    "discovery_agent_failed agent=%s keyword=%s location=%s error=%s",
                    agent.name,
                    keyword,
                    location,
                    exc,
                )

            run_result["agents"].append(agent_result)
            run_result["total_scraped"] += agent_result["scraped"]
            run_result["total_created"] += agent_result["created"]
            run_result["total_duplicates"] += agent_result["duplicates"]
            run_result["total_failed"] += agent_result["failed"]

            logger.info(
                "discovery_agent_summary agent=%s keyword=%s location=%s scraped=%s created=%s duplicates=%s failed=%s status=%s",
                agent_result["agent"],
                keyword,
                location,
                agent_result["scraped"],
                agent_result["created"],
                agent_result["duplicates"],
                agent_result["failed"],
                agent_result["status"],
            )
        break

    run_result["finished_at"] = datetime.now(timezone.utc).isoformat()
    logger.info(
        "discovery_run_completed keyword=%s location=%s total_scraped=%s total_created=%s total_duplicates=%s total_failed=%s",
        keyword,
        location,
        run_result["total_scraped"],
        run_result["total_created"],
        run_result["total_duplicates"],
        run_result["total_failed"],
    )
    return run_result
