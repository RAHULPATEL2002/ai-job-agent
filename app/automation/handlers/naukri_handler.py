"""
Naukri application handler.
"""

from __future__ import annotations

from app.automation.handlers.base_handler import ApplyMode, ApplicationResult, BaseATSHandler, CandidateProfile
from app.automation.playwright_engine import PlaywrightEngine
from app.core.logging import get_logger

logger = get_logger(__name__)


class NaukriHandler(BaseATSHandler):
    platform = "naukri"
    host_tokens = ("naukri.com",)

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
                    "button:has-text('Apply on company site')",
                    "a:has-text('Apply')",
                ],
            )
            await self._fill_common_fields(engine=engine, page=page, profile=profile)

            return await self._submit_or_wait(
                engine=engine,
                page=page,
                mode=mode,
                submit_selectors=[
                    "button[type='submit']",
                    "button:has-text('Submit')",
                    "button:has-text('Continue')",
                ],
                screenshot_stem="naukri",
            )

        try:
            return await engine.with_retry(_run)
        except Exception as exc:  # noqa: BLE001
            logger.warning("naukri_apply_failed job_url=%s error=%s", job_url, exc)
            return ApplicationResult(
                success=False,
                status="failed",
                message=f"Naukri apply failed: {exc}",
                ats_platform=self.platform,
            )
