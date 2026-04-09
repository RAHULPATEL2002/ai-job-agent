"""
Celery tasks for discovery, auto-apply, and referral follow-ups.
"""

from __future__ import annotations

import asyncio
import json
from uuid import UUID

from app.agents.auto_apply_agent import AutoApplyAgent
from app.agents.followup_agent import FollowupAgent
from app.agents.job_discovery_agent import JobDiscoveryAgent
from app.core.database import db, init_db
from app.core.logging import get_logger
from app.services.agent_run_service import AgentRunService
from app.workers.celery_app import celery_app

logger = get_logger(__name__)


async def _run_job_discovery_async(
    *,
    user_id: str,
    keyword: str,
    location: str,
    experience_level: str | None,
    remote_preference: bool | None,
    agent_run_id: str | None,
) -> dict:
    if db.session_maker is None:
        await init_db()

    async for session in db.get_session():
        try:
            agent = JobDiscoveryAgent(session)
            result = await agent.discover(
                user_id=UUID(user_id),
                keyword=keyword,
                location=location,
                experience_level=experience_level,
                remote_preference=remote_preference,
            )
            if agent_run_id:
                await AgentRunService.mark_completed(
                    session=session,
                    run_id=UUID(agent_run_id),
                    result_summary=json.dumps(result, ensure_ascii=True),
                )
            return result
        except Exception as exc:  # noqa: BLE001
            if agent_run_id:
                await AgentRunService.mark_failed(
                    session=session,
                    run_id=UUID(agent_run_id),
                    error_message=str(exc),
                )
            logger.exception("task_run_job_discovery_failed user_id=%s", user_id)
            raise
        finally:
            break
    return {"status": "failed", "detail": "Unable to open database session"}


@celery_app.task(name="app.workers.tasks.run_job_discovery")
def run_job_discovery(
    user_id: str,
    keyword: str,
    location: str,
    experience_level: str | None = None,
    remote_preference: bool | None = None,
    agent_run_id: str | None = None,
):
    """Run autonomous job discovery for one user."""
    logger.info(
        "task_run_job_discovery_started user_id=%s keyword=%s location=%s",
        user_id,
        keyword,
        location,
    )
    return asyncio.run(
        _run_job_discovery_async(
            user_id=user_id,
            keyword=keyword,
            location=location,
            experience_level=experience_level,
            remote_preference=remote_preference,
            agent_run_id=agent_run_id,
        )
    )


async def _run_auto_apply_async(
    *,
    user_id: str,
    threshold: float | None,
    max_applications: int | None,
    mode: str | None,
    agent_run_id: str | None,
) -> dict:
    if db.session_maker is None:
        await init_db()

    async for session in db.get_session():
        try:
            agent = AutoApplyAgent(session)
            result = await agent.auto_apply(
                user_id=UUID(user_id),
                threshold=threshold,
                max_applications=max_applications,
                mode=mode,
            )
            if agent_run_id:
                await AgentRunService.mark_completed(
                    session=session,
                    run_id=UUID(agent_run_id),
                    result_summary=json.dumps(result, ensure_ascii=True),
                )
            return result
        except Exception as exc:  # noqa: BLE001
            if agent_run_id:
                await AgentRunService.mark_failed(
                    session=session,
                    run_id=UUID(agent_run_id),
                    error_message=str(exc),
                )
            logger.exception("task_run_auto_apply_failed user_id=%s", user_id)
            raise
        finally:
            break
    return {"status": "failed", "detail": "Unable to open database session"}


@celery_app.task(name="app.workers.tasks.run_auto_apply")
def run_auto_apply(
    user_id: str,
    threshold: float | None = None,
    max_applications: int | None = None,
    mode: str | None = None,
    agent_run_id: str | None = None,
):
    """Run auto-apply for one user."""
    logger.info(
        "task_run_auto_apply_started user_id=%s threshold=%s max_applications=%s mode=%s",
        user_id,
        threshold,
        max_applications,
        mode,
    )
    return asyncio.run(
        _run_auto_apply_async(
            user_id=user_id,
            threshold=threshold,
            max_applications=max_applications,
            mode=mode,
            agent_run_id=agent_run_id,
        )
    )


async def _run_referral_followups_async(agent_run_id: str | None = None) -> dict:
    if db.session_maker is None:
        await init_db()

    async for session in db.get_session():
        try:
            agent = FollowupAgent()
            result = await agent.run_referral_followups(session)
            if agent_run_id:
                await AgentRunService.mark_completed(
                    session=session,
                    run_id=UUID(agent_run_id),
                    result_summary=json.dumps(result, ensure_ascii=True),
                )
            return result
        except Exception as exc:  # noqa: BLE001
            if agent_run_id:
                await AgentRunService.mark_failed(
                    session=session,
                    run_id=UUID(agent_run_id),
                    error_message=str(exc),
                )
            logger.exception("task_run_referral_followups_failed")
            raise
        finally:
            break
    return {"status": "failed", "detail": "Unable to open database session"}


@celery_app.task(name="app.workers.tasks.run_referral_followups")
def run_referral_followups(agent_run_id: str | None = None):
    """Process due referral followups."""
    logger.info("task_run_referral_followups_started agent_run_id=%s", agent_run_id)
    return asyncio.run(_run_referral_followups_async(agent_run_id=agent_run_id))
