"""
Base contracts and shared helpers for ATS application handlers.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Sequence

from app.automation.playwright_engine import PlaywrightEngine
from app.core.logging import get_logger

logger = get_logger(__name__)


class ApplyMode(str, Enum):
    ASSISTED = "assisted"
    FULLY_AUTO = "fully_auto"


@dataclass(slots=True)
class CandidateProfile:
    name: str
    email: str
    phone: str | None
    experience_years: int
    resume_file_path: str | None


@dataclass(slots=True)
class ApplicationResult:
    success: bool
    status: str
    message: str
    ats_platform: str
    screenshot_path: str | None = None
    confirmation_text: str | None = None


class BaseATSHandler:
    platform: str = "unknown"
    host_tokens: tuple[str, ...] = ()

    def can_handle(self, url: str) -> bool:
        lowered = (url or "").lower()
        return any(token in lowered for token in self.host_tokens)

    async def apply(
        self,
        *,
        engine: PlaywrightEngine,
        job_url: str,
        profile: CandidateProfile,
        mode: ApplyMode,
    ) -> ApplicationResult:
        raise NotImplementedError

    async def _fill_common_fields(
        self,
        *,
        engine: PlaywrightEngine,
        page,
        profile: CandidateProfile,
    ) -> None:
        await engine.fill_first(
            page,
            ["input[name='name']", "input#name", "input[autocomplete='name']", "input[placeholder*='Name']"],
            profile.name,
        )
        await engine.fill_first(
            page,
            ["input[name='email']", "input#email", "input[type='email']", "input[autocomplete='email']"],
            profile.email,
        )
        await engine.fill_first(
            page,
            ["input[name='phone']", "input[type='tel']", "input#phone", "input[autocomplete='tel']"],
            profile.phone,
        )
        await engine.fill_first(
            page,
            [
                "input[name='experience']",
                "input#experience",
                "input[placeholder*='Experience']",
                "textarea[name='experience']",
            ],
            str(profile.experience_years),
        )
        await engine.upload_first(
            page,
            [
                "input[type='file'][name*='resume']",
                "input[type='file'][id*='resume']",
                "input[type='file']",
            ],
            profile.resume_file_path,
        )

    async def _submit_or_wait(
        self,
        *,
        engine: PlaywrightEngine,
        page,
        mode: ApplyMode,
        submit_selectors: Sequence[str],
        screenshot_stem: str,
    ) -> ApplicationResult:
        if mode == ApplyMode.ASSISTED:
            screenshot_path = await engine.screenshot(page, stem=f"{screenshot_stem}_assisted_prefill")
            return ApplicationResult(
                success=False,
                status="processing",
                message="Form prefilled. Waiting for user confirmation in assisted mode.",
                ats_platform=self.platform,
                screenshot_path=screenshot_path,
                confirmation_text=None,
            )

        clicked = await engine.click_first(page, submit_selectors)
        if not clicked:
            screenshot_path = await engine.screenshot(page, stem=f"{screenshot_stem}_submit_missing")
            return ApplicationResult(
                success=False,
                status="failed",
                message="Submit button was not detected.",
                ats_platform=self.platform,
                screenshot_path=screenshot_path,
                confirmation_text=None,
            )

        await engine.human_delay(1200, 2500)
        confirmation = ""
        for phrase in ("thank you", "application submitted", "received your application", "successfully submitted"):
            if await page.locator(f"text=/{phrase}/i").count():
                confirmation = phrase
                break

        screenshot_path = await engine.screenshot(page, stem=f"{screenshot_stem}_submitted")
        if confirmation:
            return ApplicationResult(
                success=True,
                status="submitted",
                message="Application submitted successfully.",
                ats_platform=self.platform,
                screenshot_path=screenshot_path,
                confirmation_text=confirmation,
            )

        return ApplicationResult(
            success=True,
            status="submitted",
            message="Submission attempted; explicit confirmation text not found.",
            ats_platform=self.platform,
            screenshot_path=screenshot_path,
            confirmation_text=None,
        )
