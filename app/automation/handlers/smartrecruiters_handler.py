"""
SmartRecruiters ATS application handler.
"""

from __future__ import annotations

from app.automation.handlers.base_handler import ApplyMode, ApplicationResult, BaseATSHandler, CandidateProfile
from app.automation.playwright_engine import PlaywrightEngine
from app.core.logging import get_logger

logger = get_logger(__name__)


class SmartRecruitersHandler(BaseATSHandler):
    platform = "smartrecruiters"
    host_tokens = ("smartrecruiters.com",)

    async def apply(
        self,
        *,
        engine: PlaywrightEngine,
        job_url: str,
        profile: CandidateProfile,
        mode: ApplyMode,
    ) -> ApplicationResult:
        async def _run() -> ApplicationResult:
            page = await engine.new_page()
            await engine.goto(page, job_url)
            await engine.click_first(
                page,
                [
                    "button:has-text('Apply')",
                    "a:has-text('Apply')",
                ],
            )
            await self._fill_common_fields(engine=engine, page=page, profile=profile)
            return await self._submit_or_wait(
                engine=engine,
                page=page,
                mode=mode,
                submit_selectors=["button[type='submit']", "button:has-text('Submit')"],
                screenshot_stem="smartrecruiters",
            )

        try:
            return await engine.with_retry(_run)
        except Exception as exc:  # noqa: BLE001
            logger.warning("smartrecruiters_apply_failed job_url=%s error=%s", job_url, exc)
            return ApplicationResult(
                success=False,
                status="failed",
                message=f"SmartRecruiters apply failed: {exc}",
                ats_platform=self.platform,
            )
