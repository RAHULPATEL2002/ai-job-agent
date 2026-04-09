"""
Periodic job discovery Celery tasks.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any

from redis import Redis

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.job_discovery_service import discover_jobs
from app.workers.celery_app import celery_app

logger = get_logger(__name__)
settings = get_settings()

DISCOVERY_STATUS_KEY = "job_discovery:last_status"


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _redis_client() -> Redis | None:
    try:
        return Redis.from_url(settings.REDIS_URL, decode_responses=True)
    except Exception as exc:  # noqa: BLE001
        logger.warning("discovery_redis_connection_failed error=%s", exc)
        return None


def _write_discovery_status(payload: dict[str, Any]) -> None:
    client = _redis_client()
    if client is None:
        return
    try:
        client.set(DISCOVERY_STATUS_KEY, json.dumps(payload, ensure_ascii=True))
    except Exception as exc:  # noqa: BLE001
        logger.warning("discovery_status_write_failed error=%s", exc)


def get_last_discovery_status() -> dict[str, Any]:
    """Read latest discovery status snapshot from Redis."""
    client = _redis_client()
    if client is None:
        return {"status": "unknown", "detail": "Redis unavailable"}

    try:
        raw = client.get(DISCOVERY_STATUS_KEY)
        if not raw:
            return {"status": "idle", "detail": "No discovery run recorded yet"}
        payload = json.loads(raw)
        if isinstance(payload, dict):
            return payload
    except Exception as exc:  # noqa: BLE001
        logger.warning("discovery_status_read_failed error=%s", exc)
    return {"status": "unknown", "detail": "Failed to parse discovery status"}


def _query_pairs_from_settings() -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for entry in settings.DISCOVERY_QUERIES:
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


async def _run_periodic_discovery_async(
    keyword: str | None = None,
    location: str | None = None,
) -> dict[str, Any]:
    queries = [(keyword.strip(), location.strip())] if keyword and location else _query_pairs_from_settings()
    run_summary: dict[str, Any] = {
        "status": "running",
        "started_at": _utcnow_iso(),
        "queries": [],
        "total_scraped": 0,
        "total_created": 0,
        "total_duplicates": 0,
        "total_failed": 0,
    }

    for item_keyword, item_location in queries:
        result = await discover_jobs(keyword=item_keyword, location=item_location)
        run_summary["queries"].append(result)
        run_summary["total_scraped"] += result.get("total_scraped", 0)
        run_summary["total_created"] += result.get("total_created", 0)
        run_summary["total_duplicates"] += result.get("total_duplicates", 0)
        run_summary["total_failed"] += result.get("total_failed", 0)

    run_summary["status"] = "completed"
    run_summary["finished_at"] = _utcnow_iso()
    return run_summary


@celery_app.task(bind=True, name="app.workers.tasks.discovery_tasks.run_periodic_discovery")
def run_periodic_discovery(self, keyword: str | None = None, location: str | None = None):
    """Run multi-site discovery for configured keyword/location pairs."""
    status_payload: dict[str, Any] = {
        "status": "running",
        "started_at": _utcnow_iso(),
        "task_id": self.request.id,
        "keyword_override": keyword,
        "location_override": location,
    }
    _write_discovery_status(status_payload)

    try:
        result = asyncio.run(_run_periodic_discovery_async(keyword=keyword, location=location))
        _write_discovery_status(result)
        return result
    except Exception as exc:  # noqa: BLE001
        failed = {
            "status": "failed",
            "started_at": status_payload["started_at"],
            "finished_at": _utcnow_iso(),
            "task_id": self.request.id,
            "keyword_override": keyword,
            "location_override": location,
            "error": str(exc),
        }
        _write_discovery_status(failed)
        logger.exception("periodic_discovery_failed")
        raise
