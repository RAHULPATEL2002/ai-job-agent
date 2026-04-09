"""
Scheduler-triggered Celery tasks for daily/weekly orchestration.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from typing import Iterable

from redis import Redis
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import db, init_db
from app.core.logging import get_logger
from app.models import Resume, User
from app.services.agent_run_service import AgentRunService
from app.workers.celery_app import celery_app

logger = get_logger(__name__)
settings = get_settings()


def _redis_client() -> Redis | None:
    try:
        return Redis.from_url(settings.REDIS_URL, decode_responses=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("scheduler_redis_unavailable error=%s", exc)
        return None


def _idempotency_key(task_name: str, cadence: str) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    if cadence == "weekly":
        iso = now.isocalendar()
        token = f"{iso.year}-W{iso.week}"
        ttl_seconds = 8 * 24 * 60 * 60
    else:
        token = now.date().isoformat()
        ttl_seconds = 26 * 60 * 60
    return f"scheduler:{task_name}:{token}", ttl_seconds


def _acquire_idempotency_lock(task_name: str, cadence: str) -> bool:
    key, ttl_seconds = _idempotency_key(task_name, cadence)
    client = _redis_client()
    if client is None:
        return True
    try:
        acquired = client.set(name=key, value="1", nx=True, ex=ttl_seconds)
        return bool(acquired)
    except Exception as exc:  # noqa: BLE001
        logger.warning("scheduler_idempotency_check_failed key=%s error=%s", key, exc)
        return True


def _iter_query_pairs(queries: Iterable[str]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for entry in queries:
        normalized = entry.strip()
        if not normalized:
            continue
        if "|" in normalized:
            keyword, location = normalized.split("|", 1)
        elif "@" in normalized:
            keyword, location = normalized.split("@", 1)
        else:
            keyword, location = normalized, "Remote"
        keyword = keyword.strip()
        location = location.strip() or "Remote"
        if keyword:
            pairs.append((keyword, location))
    if pairs:
        return pairs
    return [("python developer", "Remote")]


async def _schedule_daily_job_discovery_async() -> dict:
    if db.session_maker is None:
        await init_db()

    from app.workers.tasks.automation_tasks import run_job_discovery

    query_pairs = _iter_query_pairs(settings.DISCOVERY_QUERIES)
    queued_tasks = 0

    async for session in db.get_session():
        users = (
            await session.execute(
                select(User).where(User.is_active.is_(True)).order_by(User.created_at.asc())
            )
        ).scalars().all()

        for user in users:
            for keyword, location in query_pairs:
                run = await AgentRunService.create_run(
                    session=session,
                    user_id=user.id,
                    agent_type="job_discovery_scheduler",
                    summary_payload={
                        "source": "scheduler_daily_discovery",
                        "keyword": keyword,
                        "location": location,
                        "status": "queued",
                    },
                )
                task = run_job_discovery.delay(
                    user_id=str(user.id),
                    keyword=keyword,
                    location=location,
                    experience_level=settings.DISCOVERY_DEFAULT_EXPERIENCE_LEVEL,
                    remote_preference=settings.DISCOVERY_DEFAULT_REMOTE_PREFERENCE,
                    agent_run_id=str(run.id),
                )
                await AgentRunService.update_summary(
                    session=session,
                    run_id=run.id,
                    user_id=user.id,
                    summary_payload={
                        "source": "scheduler_daily_discovery",
                        "keyword": keyword,
                        "location": location,
                        "task_id": task.id,
                        "status": "queued",
                    },
                )
                queued_tasks += 1
        break

    return {
        "status": "completed",
        "queued_discovery_tasks": queued_tasks,
        "queries": query_pairs,
    }


@celery_app.task(name="app.workers.tasks.schedule_daily_job_discovery")
def schedule_daily_job_discovery():
    """Daily discovery fan-out across active users."""
    if not _acquire_idempotency_lock("daily_job_discovery", "daily"):
        return {"status": "skipped", "reason": "already_ran_for_current_day"}
    return asyncio.run(_schedule_daily_job_discovery_async())


async def _schedule_weekly_resume_reanalysis_async() -> dict:
    if db.session_maker is None:
        await init_db()

    from app.workers.tasks.core_tasks import analyze_resume

    queued_tasks = 0
    async for session in db.get_session():
        query = (
            select(Resume.id, Resume.user_id)
            .join(User, User.id == Resume.user_id)
            .where(
                User.is_active.is_(True),
                Resume.is_active.is_(True),
            )
            .order_by(Resume.updated_at.desc())
        )
        rows = (await session.execute(query)).all()
        for resume_id, user_id in rows:
            analyze_resume.delay(user_id=str(user_id), resume_id=str(resume_id))
            queued_tasks += 1
        break
    return {
        "status": "completed",
        "queued_resume_analysis_tasks": queued_tasks,
    }


@celery_app.task(name="app.workers.tasks.schedule_weekly_resume_reanalysis")
def schedule_weekly_resume_reanalysis():
    """Weekly resume re-analysis scheduler."""
    if not _acquire_idempotency_lock("weekly_resume_reanalysis", "weekly"):
        return {"status": "skipped", "reason": "already_ran_for_current_week"}
    return asyncio.run(_schedule_weekly_resume_reanalysis_async())


@celery_app.task(name="app.workers.tasks.schedule_daily_referral_followups")
def schedule_daily_referral_followups():
    """Daily referral follow-up check scheduler."""
    if not _acquire_idempotency_lock("daily_referral_followups", "daily"):
        return {"status": "skipped", "reason": "already_ran_for_current_day"}

    from app.workers.tasks.automation_tasks import run_referral_followups

    task = run_referral_followups.delay()
    return {
        "status": "completed",
        "queued_followup_task_id": task.id,
    }
