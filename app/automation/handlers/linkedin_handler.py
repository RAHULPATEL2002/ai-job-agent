"""
LinkedIn Easy Apply handler.
"""

from __future__ import annotations

from app.automation.handlers.base_handler import ApplyMode, ApplicationResult, BaseATSHandler, CandidateProfile
from app.automation.playwright_engine import PlaywrightEngine
from app.core.logging import get_logger

logger = get_logger(__name__)


class LinkedInHandler(BaseATSHandler):
    platform = "linkedin_easy_apply"
    host_tokens = ("linkedin.com",)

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

            clicked = await engine.click_first(
                page,
                [
                    "button.jobs-apply-button",
                    "button:has-text('Easy Apply')",
                    "button:has-text('Apply')",
                ],
            )
            if not clicked:
                screenshot_path = await engine.screenshot(page, stem="linkedin_no_easy_apply")
                return ApplicationResult(
                    success=False,
                    status="failed",
                    message="LinkedIn Easy Apply button not available.",
                    ats_platform=self.platform,
                    screenshot_path=screenshot_path,
                )

            await self._fill_common_fields(engine=engine, page=page, profile=profile)
            return await self._submit_or_wait(
                engine=engine,
                page=page,
                mode=mode,
                submit_selectors=[
                    "button[aria-label='Submit application']",
                    "button:has-text('Submit application')",
                    "button:has-text('Submit')",
                ],
                screenshot_stem="linkedin",
            )

        try:
            return await engine.with_retry(_run)
        except Exception as exc:  # noqa: BLE001
            logger.warning("linkedin_apply_failed job_url=%s error=%s", job_url, exc)
            return ApplicationResult(
                success=False,
                status="failed",
                message=f"LinkedIn apply failed: {exc}",
                ats_platform=self.platform,
            )
