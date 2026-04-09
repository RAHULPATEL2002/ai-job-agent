"""
Production auto-apply orchestration service with ATS dispatch.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from redis.asyncio import Redis
from sqlalchemy import and_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.automation.ats_detector import AutoApplyPlatformDetector
from app.automation.handlers import (
    ApplyMode,
    ApplicationResult,
    AshbyHandler,
    CandidateProfile,
    GreenhouseHandler,
    LeverHandler,
    LinkedInHandler,
    NaukriHandler,
    SmartRecruitersHandler,
    WorkdayHandler,
)
from app.automation.handlers.base_handler import BaseATSHandler
from app.automation.playwright_engine import EngineConfig, PlaywrightEngine
from app.core.config import get_settings
from app.core.logging import get_logger
from app.models import Application, Job, Resume, User

logger = get_logger(__name__)
settings = get_settings()


@dataclass(slots=True)
class CandidateJob:
    id: UUID
    title: str
    company: str
    source_name: str | None
    location: str | None
    job_country: str | None
    job_url: str
    posted_at: datetime | None
    salary_min_inr: float | None
    salary_max_inr: float | None
    experience_min: float | None
    is_india_job: bool | None
    is_verified_company: bool | None
    ats_supported: bool | None
    ats_platform: str | None
    match_score: float


class AutoApplyService:
    """Real browser-based auto apply engine."""

    SUPPORTED_STATUSES = {"queued", "processing", "submitted", "failed"}

    def __init__(self, session: AsyncSession):
        self.session = session
        self.handlers: list[BaseATSHandler] = [
            GreenhouseHandler(),
            LeverHandler(),
            WorkdayHandler(),
            AshbyHandler(),
            SmartRecruitersHandler(),
            LinkedInHandler(),
            NaukriHandler(),
        ]

    @staticmethod
    def detect_ats_platform(job_url: str | None, source_name: str | None = None) -> str | None:
        return AutoApplyPlatformDetector.detect_platform(job_url, source_name)

    def _resolve_handler(self, platform: str | None, job_url: str) -> BaseATSHandler | None:
        if platform is None:
            return None
        for handler in self.handlers:
            if handler.platform == platform:
                return handler
        for handler in self.handlers:
            if handler.can_handle(job_url):
                return handler
        return None

    @staticmethod
    async def _active_resume(session: AsyncSession, user_id: UUID) -> Resume | None:
        stmt = (
            select(Resume)
            .where(
                Resume.user_id == user_id,
                Resume.is_active.is_(True),
                Resume.processing_status == "completed",
            )
            .order_by(Resume.updated_at.desc())
            .limit(1)
        )
        return (await session.execute(stmt)).scalars().first()

    @staticmethod
    async def _user(session: AsyncSession, user_id: UUID) -> User | None:
        return await session.get(User, user_id)

    @staticmethod
    async def _existing_application_job_ids(session: AsyncSession, user_id: UUID) -> set[UUID]:
        stmt = select(Application.job_id).where(
            Application.user_id == user_id,
            Application.status.in_(["queued", "processing", "submitted", "applied", "auto_applied"]),
        )
        rows = (await session.execute(stmt)).all()
        return {row[0] for row in rows}

    @staticmethod
    async def _redis() -> Redis | None:
        try:
            client = Redis.from_url(settings.REDIS_URL, decode_responses=True)
            await client.ping()
            return client
        except Exception as exc:  # noqa: BLE001
            logger.warning("auto_apply_redis_unavailable error=%s", exc)
            return None

    @staticmethod
    def _daily_limit_for_plan(plan: str | None) -> int:
        normalized = (plan or "FREE").upper()
        return 30 if normalized == "PRO" else 10

    async def _remaining_daily_quota(self, user: User) -> tuple[int, int]:
        limit = self._daily_limit_for_plan(user.subscription_plan)
        day_key = datetime.now(timezone.utc).strftime("%Y%m%d")
        key = f"auto_apply:count:{day_key}:{user.id}"
        client = await self._redis()
        if client is None:
            used = int(user.auto_apply_quota_used or 0)
            return max(0, limit - used), used
        try:
            used = int(await client.get(key) or 0)
            return max(0, limit - used), used
        finally:
            await client.aclose()

    async def _consume_daily_quota(self, user: User, amount: int = 1) -> None:
        day_key = datetime.now(timezone.utc).strftime("%Y%m%d")
        key = f"auto_apply:count:{day_key}:{user.id}"
        client = await self._redis()
        if client is None:
            user.auto_apply_quota_used = int(user.auto_apply_quota_used or 0) + amount
            return
        try:
            pipeline = client.pipeline()
            pipeline.incrby(key, amount)
            pipeline.expire(key, 172800)
            await pipeline.execute()
            user.auto_apply_quota_used = int(user.auto_apply_quota_used or 0) + amount
        finally:
            await client.aclose()

    @staticmethod
    def _resume_file_path(resume: Resume) -> str | None:
        if not resume.file_name:
            return None
        candidate = Path(settings.UPLOAD_DIR) / Path(resume.file_name).name
        if candidate.exists():
            return str(candidate.resolve())
        generated_dir = Path(settings.UPLOAD_DIR) / "generated"
        generated_dir.mkdir(parents=True, exist_ok=True)
        generated = generated_dir / f"resume_{resume.id}.txt"
        if not generated.exists():
            generated.write_text(resume.resume_text or "", encoding="utf-8")
        return str(generated.resolve())

    async def _find_candidates(
        self,
        *,
        resume_embedding: list[float],
        threshold: float,
        limit: int,
    ) -> list[CandidateJob]:
        vector_literal = "[" + ",".join(f"{value:.10f}" for value in resume_embedding) + "]"
        stmt = text(
            """
            SELECT
                j.id,
                j.title,
                j.company,
                j.source_name,
                j.location,
                j.job_country,
                j.job_url,
                j.posted_at,
                j.salary_min_inr,
                j.salary_max_inr,
                j.experience_min,
                CASE
                    WHEN j.job_country IS NULL THEN NULL
                    WHEN lower(j.job_country) = 'india' THEN TRUE
                    ELSE FALSE
                END AS is_india_job,
                CASE
                    WHEN j.ats_platform IS NULL
                         AND COALESCE(j.is_verified_company, j.is_verified_job, FALSE) = FALSE THEN NULL
                    WHEN COALESCE(j.is_verified_company, j.is_verified_job, FALSE) = TRUE THEN TRUE
                    ELSE FALSE
                END AS is_verified_company,
                CASE
                    WHEN j.ats_platform IS NULL THEN NULL
                    ELSE TRUE
                END AS ats_supported,
                j.ats_platform,
                CASE
                    WHEN j.embedding IS NULL THEN 0.0
                    ELSE 1 - (j.embedding <=> CAST(:resume_embedding AS vector))
                END AS match_score
            FROM jobs AS j
            WHERE j.is_active = TRUE
              AND (j.job_country = 'India' OR j.job_country IS NULL)
            ORDER BY
                CASE
                    WHEN j.embedding IS NULL THEN 999.0
                    ELSE j.embedding <=> CAST(:resume_embedding AS vector)
                END,
                j.created_at DESC
            LIMIT :limit
            """
        )
        rows = (
            await self.session.execute(
                stmt,
                {
                    "resume_embedding": vector_literal,
                    "limit": max(1, min(200, limit)),
                },
            )
        ).mappings().all()
        if not rows:
            relaxed_stmt = text(
                """
                SELECT
                    j.id,
                    j.title,
                    j.company,
                    j.source_name,
                    j.location,
                    j.job_country,
                    j.job_url,
                    j.posted_at,
                    j.salary_min_inr,
                    j.salary_max_inr,
                    j.experience_min,
                    CASE
                        WHEN j.job_country IS NULL THEN NULL
                        WHEN lower(j.job_country) = 'india' THEN TRUE
                        ELSE FALSE
                    END AS is_india_job,
                    CASE
                        WHEN j.ats_platform IS NULL
                             AND COALESCE(j.is_verified_company, j.is_verified_job, FALSE) = FALSE THEN NULL
                        WHEN COALESCE(j.is_verified_company, j.is_verified_job, FALSE) = TRUE THEN TRUE
                        ELSE FALSE
                    END AS is_verified_company,
                    CASE
                        WHEN j.ats_platform IS NULL THEN NULL
                        ELSE TRUE
                    END AS ats_supported,
                    j.ats_platform,
                    CASE
                        WHEN j.embedding IS NULL THEN 0.0
                        ELSE 1 - (j.embedding <=> CAST(:resume_embedding AS vector))
                    END AS match_score
                FROM jobs AS j
                WHERE (j.job_country = 'India' OR j.job_country IS NULL)
                ORDER BY
                    CASE
                        WHEN j.embedding IS NULL THEN 999.0
                        ELSE j.embedding <=> CAST(:resume_embedding AS vector)
                    END,
                    j.created_at DESC
                LIMIT :limit
                """
            )
            rows = (
                await self.session.execute(
                    relaxed_stmt,
                    {
                        "resume_embedding": vector_literal,
                        "limit": max(1, min(200, limit)),
                    },
                )
            ).mappings().all()
            if rows:
                logger.warning(
                    "auto_apply_candidates_relaxed_to_inactive_or_unflagged_jobs count=%s",
                    len(rows),
                )
        logger.info("auto_apply_candidates_found count=%s", len(rows))
        candidates: list[CandidateJob] = []
        for row in rows:
            candidates.append(
                CandidateJob(
                    id=row["id"],
                    title=row["title"],
                    company=row["company"],
                    source_name=row.get("source_name"),
                    location=row.get("location"),
                    job_country=row.get("job_country"),
                    job_url=row["job_url"],
                    posted_at=row.get("posted_at"),
                    salary_min_inr=row.get("salary_min_inr"),
                    salary_max_inr=row.get("salary_max_inr"),
                    experience_min=row.get("experience_min"),
                    is_india_job=row.get("is_india_job"),
                    is_verified_company=row.get("is_verified_company"),
                    ats_supported=row.get("ats_supported"),
                    ats_platform=row.get("ats_platform"),
                    match_score=float(row.get("match_score") or 0.0),
                )
            )
        return candidates

    def _passes_smart_filter(self, *, user: User, job: CandidateJob) -> tuple[bool, str | None]:
        if job.job_country is not None and job.job_country.strip().lower() != "india":
            return False, "location_not_india"
        expected_salary = float(user.expected_salary_inr or 0.0)
        if expected_salary > 0:
            salary = float(job.salary_max_inr or job.salary_min_inr or 0.0)
            if salary and salary < expected_salary:
                return False, "salary_below_expected"
        user_exp = float(user.total_experience_years or 0.0)
        if job.experience_min is not None and float(job.experience_min) > user_exp + 2.0:
            return False, "experience_gap_too_high"
        if job.posted_at is not None:
            posted = job.posted_at
            if posted.tzinfo is None:
                posted = posted.replace(tzinfo=timezone.utc)
            if posted < datetime.now(timezone.utc) - timedelta(days=30):
                return False, "job_too_old"
        return True, None

    @staticmethod
    def _eligible_for_queue(job: CandidateJob, threshold: float) -> tuple[bool, str]:
        primary = job.match_score >= threshold and job.ats_supported is True
        fallback = job.is_verified_company is None and job.ats_supported is None
        if primary:
            return True, "primary"
        if fallback:
            logger.warning(
                "auto_apply_relaxed_queue_eligibility job_id=%s reason=missing_metadata",
                job.id,
            )
            return True, "metadata_fallback"
        return False, "not_eligible"

    async def _upsert_application(
        self,
        *,
        user_id: UUID,
        resume_id: UUID,
        job: CandidateJob,
        status: str,
        ats_platform: str | None,
        error_message: str | None = None,
        screenshot_path: str | None = None,
        submitted_at: datetime | None = None,
    ) -> Application:
        query = select(Application).where(
            and_(
                Application.user_id == user_id,
                Application.job_id == job.id,
            )
        )
        app = (await self.session.execute(query)).scalars().first()
        if app is None:
            app = Application(
                user_id=user_id,
                job_id=job.id,
                resume_id=resume_id,
                match_score=max(0.0, min(1.0, job.match_score)),
                skill_match_score=0.0,
                embedding_similarity=max(0.0, min(1.0, job.match_score)),
                experience_score=0.0,
                location_score=1.0 if (job.is_india_job is True or job.job_country is None) else 0.0,
                final_match_score=max(0.0, min(1.0, job.match_score)),
                status=status,
                ats_platform=ats_platform,
                confirmation_screenshot_path=screenshot_path,
                error_message=error_message,
                applied_at=datetime.now(timezone.utc),
                submitted_at=submitted_at,
            )
            self.session.add(app)
        else:
            app.status = status
            app.ats_platform = ats_platform
            app.confirmation_screenshot_path = screenshot_path
            app.error_message = error_message
            app.submitted_at = submitted_at
            app.match_score = max(0.0, min(1.0, job.match_score))
            app.final_match_score = max(0.0, min(1.0, job.match_score))
        return app

    @staticmethod
    async def populate_queue_from_matches(
        session: AsyncSession,
        *,
        user_id: UUID,
        resume_id: UUID,
        matches: list[dict[str, Any]],
        threshold: float | None = None,
        max_items: int = 20,
    ) -> dict[str, int]:
        """
        Populate auto-apply queue from match results without running browser automation.
        """
        target_threshold = (
            float(threshold)
            if threshold is not None
            else float(settings.AUTO_APPLY_MATCH_THRESHOLD)
        )
        existing_rows = (
            await session.execute(
                select(Application.job_id).where(
                    Application.user_id == user_id,
                    Application.status.in_(
                        ["queued", "processing", "submitted", "applied", "auto_applied"]
                    ),
                )
            )
        ).all()
        existing_job_ids = {row[0] for row in existing_rows}

        queued = 0
        skipped_threshold = 0
        skipped_existing = 0
        for item in matches:
            raw_job_id = item.get("job_id")
            if raw_job_id is None:
                continue
            try:
                job_id = raw_job_id if isinstance(raw_job_id, UUID) else UUID(str(raw_job_id))
            except ValueError:
                continue
            if job_id in existing_job_ids:
                skipped_existing += 1
                continue

            score = float(
                item.get("final_score")
                or item.get("match_score")
                or item.get("similarity_score")
                or 0.0
            )
            if score < target_threshold:
                skipped_threshold += 1
                continue

            application = Application(
                user_id=user_id,
                job_id=job_id,
                resume_id=resume_id,
                match_score=max(0.0, min(1.0, score)),
                skill_match_score=0.0,
                embedding_similarity=max(0.0, min(1.0, float(item.get("similarity_score") or score))),
                experience_score=0.0,
                location_score=1.0 if item.get("is_india_job") else 0.5,
                final_match_score=max(0.0, min(1.0, score)),
                status="queued",
                ats_platform=item.get("ats_platform"),
                applied_at=datetime.now(timezone.utc),
            )
            session.add(application)
            existing_job_ids.add(job_id)
            queued += 1
            if queued >= max(1, max_items):
                break

        if queued > 0:
            await session.commit()

        logger.info(
            "auto_apply_queue_populated user_id=%s resume_id=%s queued=%s skipped_existing=%s skipped_threshold=%s",
            user_id,
            resume_id,
            queued,
            skipped_existing,
            skipped_threshold,
        )
        return {
            "queued": queued,
            "skipped_existing": skipped_existing,
            "skipped_threshold": skipped_threshold,
        }

    async def run(
        self,
        *,
        user_id: UUID,
        mode: ApplyMode = ApplyMode.ASSISTED,
        threshold: float = 0.72,
        max_applications: int = 10,
    ) -> dict[str, Any]:
        user = await self._user(self.session, user_id)
        if user is None:
            return {"status": "failed", "reason": "user_not_found", "processed": 0}
        if mode == ApplyMode.FULLY_AUTO and (user.subscription_plan or "FREE").upper() != "PRO":
            return {
                "status": "skipped",
                "reason": "premium_required_for_fully_auto_mode",
                "processed": 0,
            }

        remaining_quota, used = await self._remaining_daily_quota(user)
        if remaining_quota <= 0:
            return {
                "status": "skipped",
                "reason": "daily_limit_reached",
                "limit": self._daily_limit_for_plan(user.subscription_plan),
                "used": used,
                "processed": 0,
            }

        resume = await self._active_resume(self.session, user_id)
        if resume is None or not resume.resume_embedding:
            return {"status": "skipped", "reason": "missing_active_resume_embedding", "processed": 0}

        existing_job_ids = await self._existing_application_job_ids(self.session, user_id)
        target = min(max_applications, remaining_quota)
        candidates = await self._find_candidates(
            resume_embedding=resume.resume_embedding,
            threshold=threshold,
            limit=max(target * 8, 50),
        )

        profile = CandidateProfile(
            name=user.name,
            email=user.email,
            phone=None,
            experience_years=int(user.total_experience_years or resume.experience_years or 0),
            resume_file_path=self._resume_file_path(resume),
        )

        processed = 0
        submitted = 0
        queued_or_processing = 0
        failed = 0
        filtered = 0
        skipped_existing = 0
        unsupported = 0
        results: list[dict[str, Any]] = []

        async with PlaywrightEngine(
            EngineConfig(
                headless=bool(settings.PLAYWRIGHT_HEADLESS),
                proxy_server=settings.PLAYWRIGHT_PROXY_SERVER,
                timeout_ms=45_000,
                min_delay_ms=250,
                max_delay_ms=800,
                screenshot_dir="logs/automation",
                retries=1,
            )
        ) as engine:
            for job in candidates:
                if processed >= target:
                    break
                if job.id in existing_job_ids:
                    skipped_existing += 1
                    continue

                passed, _ = self._passes_smart_filter(user=user, job=job)
                if not passed:
                    filtered += 1
                    continue

                ats_platform = job.ats_platform or self.detect_ats_platform(job.job_url)
                eligible, eligibility_reason = self._eligible_for_queue(job, threshold)
                if not eligible:
                    filtered += 1
                    continue
                handler = self._resolve_handler(ats_platform, job.job_url)

                job_row = await self.session.get(Job, job.id)
                if job_row is not None:
                    if not job_row.ats_platform and ats_platform:
                        job_row.ats_platform = ats_platform
                    if job.is_india_job is not None:
                        job_row.is_india_job = bool(job.is_india_job)
                    if job.is_verified_company is not None:
                        job_row.is_verified_company = bool(job.is_verified_company)

                app = await self._upsert_application(
                    user_id=user_id,
                    resume_id=resume.id,
                    job=job,
                    status="processing" if mode == ApplyMode.ASSISTED else "queued",
                    ats_platform=ats_platform,
                )
                await self.session.flush()

                if handler is None:
                    unsupported += 1
                    queued_or_processing += 1
                    processed += 1
                    await self._upsert_application(
                        user_id=user_id,
                        resume_id=resume.id,
                        job=job,
                        status="queued",
                        ats_platform=ats_platform,
                        error_message=(
                            "ATS handler unavailable; queued for manual review."
                            if eligibility_reason == "metadata_fallback"
                            else None
                        ),
                    )
                    await self._consume_daily_quota(user, 1)
                    results.append(
                        {
                            "job_id": str(job.id),
                            "title": job.title,
                            "company": job.company,
                            "ats_platform": ats_platform,
                            "status": "queued",
                            "message": "Queued (ATS handler unavailable).",
                            "screenshot": None,
                        }
                    )
                    await self.session.commit()
                    continue

                result: ApplicationResult = await handler.apply(
                    engine=engine,
                    job_url=job.job_url,
                    profile=profile,
                    mode=mode,
                )
                screenshot_ref = result.screenshot_path
                if screenshot_ref:
                    screenshot_ref = f"/automation-screenshots/{Path(screenshot_ref).name}"

                final_status = result.status
                submitted_at = datetime.now(timezone.utc) if result.status == "submitted" else None
                if result.success and result.status == "submitted":
                    submitted += 1
                elif result.status in {"processing", "queued"}:
                    queued_or_processing += 1
                else:
                    failed += 1

                await self._upsert_application(
                    user_id=user_id,
                    resume_id=resume.id,
                    job=job,
                    status=final_status,
                    ats_platform=result.ats_platform,
                    error_message=result.message if final_status == "failed" else None,
                    screenshot_path=screenshot_ref,
                    submitted_at=submitted_at,
                )
                if final_status == "submitted":
                    app.auto_applied_at = datetime.now(timezone.utc)
                    app.applied_at = datetime.now(timezone.utc)
                processed += 1
                existing_job_ids.add(job.id)
                await self._consume_daily_quota(user, 1)
                results.append(
                    {
                        "job_id": str(job.id),
                        "title": job.title,
                        "company": job.company,
                        "ats_platform": result.ats_platform,
                        "status": final_status,
                        "message": result.message,
                        "screenshot": screenshot_ref,
                    }
                )
                await self.session.commit()

        return {
            "status": "completed",
            "mode": mode.value,
            "threshold": threshold,
            "processed": processed,
            "submitted": submitted,
            "queued_or_processing": queued_or_processing,
            "failed": failed,
            "filtered": filtered,
            "skipped_existing": skipped_existing,
            "unsupported": unsupported,
            "daily_limit": self._daily_limit_for_plan(user.subscription_plan),
            "results": results,
        }
