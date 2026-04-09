"""Recompute embeddings for existing jobs using current embedding provider/fallback.

Usage:
  python -m app.scripts.reembed_jobs --limit 5000
"""

from __future__ import annotations

import argparse
import asyncio
import json

from sqlalchemy import select

from app.core.database import db, init_db
from app.models import Job
from app.services.embedding_service import generate_embedding
from app.services.job_ingestion_service import JobIngestionService


async def run(limit: int) -> dict[str, int]:
    if db.session_maker is None:
        await init_db()

    async for session in db.get_session():
        jobs = (
            (
                await session.execute(
                    select(Job).order_by(Job.updated_at.desc()).limit(max(1, limit))
                )
            )
            .scalars()
            .all()
        )
        updated = 0
        failed = 0
        for job in jobs:
            try:
                text = f"{job.title}\n{job.company}\n{job.location or ''}\n{job.description or ''}"
                embedding = await generate_embedding(text)
                job.embedding = JobIngestionService._normalize_embedding_dimension(embedding)
                updated += 1
            except Exception:
                failed += 1
        await session.commit()
        return {"processed": len(jobs), "updated": updated, "failed": failed}
    return {"processed": 0, "updated": 0, "failed": 0}


async def main() -> None:
    parser = argparse.ArgumentParser(description="Recompute embeddings for stored jobs.")
    parser.add_argument("--limit", type=int, default=5000, help="Max jobs to process.")
    args = parser.parse_args()

    summary = await run(limit=max(1, int(args.limit)))
    print(json.dumps(summary, ensure_ascii=True))


if __name__ == "__main__":
    asyncio.run(main())

