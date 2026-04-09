"""
Agent run persistence helpers.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models import AgentRun

logger = get_logger(__name__)


class AgentRunService:
    """Create and update agent run records."""

    @staticmethod
    async def create_run(
        session: AsyncSession,
        *,
        user_id: UUID,
        agent_type: str,
        summary_payload: dict[str, Any] | None = None,
    ) -> AgentRun:
        run = AgentRun(
            user_id=user_id,
            agent_type=agent_type,
            started_at=datetime.utcnow(),
            status="running",
            result_summary=json.dumps(summary_payload or {}, ensure_ascii=True),
        )
        session.add(run)
        await session.commit()
        await session.refresh(run)
        return run

    @staticmethod
    async def update_summary(
        session: AsyncSession,
        *,
        run_id: UUID,
        user_id: UUID | None = None,
        summary_payload: dict[str, Any],
    ) -> bool:
        query = select(AgentRun).where(AgentRun.id == run_id)
        if user_id is not None:
            query = query.where(AgentRun.user_id == user_id)

        run = (await session.execute(query)).scalar_one_or_none()
        if run is None:
            return False

        run.result_summary = json.dumps(summary_payload, ensure_ascii=True)
        run.updated_at = datetime.utcnow()
        await session.commit()
        return True

    @staticmethod
    async def mark_completed(
        session: AsyncSession,
        *,
        run_id: UUID,
        result_summary: str,
    ) -> None:
        run = await session.get(AgentRun, run_id)
        if run is None:
            return
        run.status = "completed"
        run.ended_at = datetime.utcnow()
        run.result_summary = result_summary
        run.updated_at = datetime.utcnow()
        await session.commit()
        logger.info("agent_run_completed run_id=%s", run_id)

    @staticmethod
    async def mark_failed(
        session: AsyncSession,
        *,
        run_id: UUID,
        error_message: str,
    ) -> None:
        run = await session.get(AgentRun, run_id)
        if run is None:
            return
        run.status = "failed"
        run.ended_at = datetime.utcnow()
        run.error_message = error_message
        run.updated_at = datetime.utcnow()
        await session.commit()
        logger.info("agent_run_failed run_id=%s", run_id)
