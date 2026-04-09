"""
Run repeated high-volume ingestion cycles from APIs + career pages.

Usage:
  python -m app.scripts.run_mass_ingestion --cycles 20 --pause 60 --max-urls 1000
"""

from __future__ import annotations

import argparse
import asyncio
import json
from datetime import datetime, timezone

from app.core.config import get_settings
from app.core.database import db, init_db
from app.services.career_scraper import CareerScraperService
from app.services.job_ingestion_service import JobIngestionService

settings = get_settings()


async def _run_once(max_urls: int) -> dict:
    async for session in db.get_session():
        api_ingestion = await JobIngestionService.ingest_from_sources(session)
        career_ingestion = await CareerScraperService.scrape_and_ingest_chunked(
            session,
            max_urls=max_urls,
            chunk_size=80,
        )
        embedding_backfill = await JobIngestionService.backfill_missing_embeddings(session)
        deactivated = await JobIngestionService.deactivate_old_jobs(
            session,
            days=settings.JOB_DEACTIVATE_DAYS,
        )
        return {
            "status": "completed",
            "api_ingestion": api_ingestion,
            "career_ingestion": career_ingestion,
            "embedding_backfill": embedding_backfill,
            "deactivated_old_jobs": deactivated,
        }
    return {"status": "failed", "detail": "Unable to open database session"}


async def main() -> None:
    parser = argparse.ArgumentParser(description="Run repeated ingestion cycles.")
    parser.add_argument("--cycles", type=int, default=1, help="Number of ingestion cycles.")
    parser.add_argument("--pause", type=int, default=30, help="Pause (seconds) between cycles.")
    parser.add_argument(
        "--max-urls",
        type=int,
        default=500,
        help="Max career URLs per cycle.",
    )
    args = parser.parse_args()

    if db.session_maker is None:
        await init_db()

    cycles = max(1, int(args.cycles))
    pause_seconds = max(0, int(args.pause))
    max_urls = max(1, int(args.max_urls))

    for idx in range(1, cycles + 1):
        started = datetime.now(timezone.utc)
        summary = await _run_once(max_urls=max_urls)
        print(
            json.dumps(
                {
                    "cycle": idx,
                    "started_at": started.isoformat(),
                    "max_urls": max_urls,
                    "summary": summary,
                },
                ensure_ascii=True,
            )
        )
        if idx < cycles and pause_seconds > 0:
            await asyncio.sleep(pause_seconds)


if __name__ == "__main__":
    asyncio.run(main())
