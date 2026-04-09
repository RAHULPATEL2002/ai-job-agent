"""
System health endpoints under API v1.
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends
from redis import Redis
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db_session
from app.core.config import get_settings
from app.models import Job
from app.workers.celery_app import celery_app

router = APIRouter(tags=["health"])
settings = get_settings()


async def _check_redis() -> str:
    def _ping() -> str:
        try:
            client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
            return "connected" if client.ping() else "disconnected"
        except Exception:
            return "disconnected"

    return await asyncio.to_thread(_ping)


async def _check_celery_worker() -> str:
    def _ping_worker() -> str:
        try:
            inspector = celery_app.control.inspect(timeout=1.0)
            response = inspector.ping()
            return "running" if response else "disconnected"
        except Exception:
            return "disconnected"

    return await asyncio.to_thread(_ping_worker)


@router.get("/health")
async def api_health(session: AsyncSession = Depends(get_db_session)) -> dict:
    """Comprehensive API health check."""
    jobs_count = 0
    try:
        await session.execute(text("SELECT 1"))
        database_status = "connected"
        jobs_count = (
            await session.execute(select(func.count()).select_from(Job))
        ).scalar_one()
    except Exception:
        database_status = "disconnected"

    redis_status, celery_status = await asyncio.gather(
        _check_redis(),
        _check_celery_worker(),
    )

    return {
        "database": database_status,
        "redis": redis_status,
        "celery": celery_status,
        "jobs_count": int(jobs_count or 0),
    }
