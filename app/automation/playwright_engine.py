"""
Reusable Playwright engine for production-grade automation flows.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from random import randint
from typing import Awaitable, Callable, Sequence, TypeVar

from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright

from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


@dataclass(slots=True)
class EngineConfig:
    headless: bool = True
    proxy_server: str | None = None
    timeout_ms: int = 45_000
    min_delay_ms: int = 250
    max_delay_ms: int = 800
    screenshot_dir: str = "logs/automation"
    retries: int = 2


class PlaywrightEngine:
    """Lifecycle wrapper with safe helpers and retries."""

    def __init__(self, config: EngineConfig | None = None):
        self.config = config or EngineConfig()
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def __aenter__(self) -> "PlaywrightEngine":
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.close()

    async def start(self) -> None:
        if self._browser is not None:
            return
        self._playwright = await async_playwright().start()
        launch_kwargs: dict = {"headless": self.config.headless}
        if self.config.proxy_server:
            launch_kwargs["proxy"] = {"server": self.config.proxy_server}
        self._browser = await self._playwright.chromium.launch(**launch_kwargs)
        self._context = await self._browser.new_context(
            viewport={"width": 1366, "height": 768},
            ignore_https_errors=True,
        )
        self._context.set_default_timeout(self.config.timeout_ms)
        logger.info(
            "playwright_engine_started headless=%s proxy=%s timeout_ms=%s",
            self.config.headless,
            bool(self.config.proxy_server),
            self.config.timeout_ms,
        )

    async def close(self) -> None:
        if self._context is not None:
            await self._context.close()
        if self._browser is not None:
            await self._browser.close()
        if self._playwright is not None:
            await self._playwright.stop()
        self._context = None
        self._browser = None
        self._playwright = None

    async def new_page(self) -> Page:
        if self._context is None:
            await self.start()
        assert self._context is not None
        page = await self._context.new_page()
        page.set_default_timeout(self.config.timeout_ms)
        return page

    async def goto(self, page: Page, url: str) -> None:
        await page.goto(url, wait_until="domcontentloaded", timeout=self.config.timeout_ms)
        await self.human_delay()

    async def human_delay(self, min_ms: int | None = None, max_ms: int | None = None) -> None:
        lower = min_ms if min_ms is not None else self.config.min_delay_ms
        upper = max_ms if max_ms is not None else self.config.max_delay_ms
        await asyncio.sleep(randint(lower, upper) / 1000.0)

    async def click_first(self, page: Page, selectors: Sequence[str]) -> bool:
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count():
                try:
                    await locator.click()
                    await self.human_delay()
                    return True
                except Exception as exc:  # noqa: BLE001
                    logger.debug("playwright_click_selector_failed selector=%s error=%s", selector, exc)
        return False

    async def fill_first(self, page: Page, selectors: Sequence[str], value: str | None) -> bool:
        if not value:
            return False
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count():
                try:
                    await locator.fill(value)
                    await self.human_delay()
                    return True
                except Exception as exc:  # noqa: BLE001
                    logger.debug("playwright_fill_selector_failed selector=%s error=%s", selector, exc)
        return False

    async def upload_first(self, page: Page, selectors: Sequence[str], file_path: str | None) -> bool:
        if not file_path:
            return False
        for selector in selectors:
            locator = page.locator(selector).first
            if await locator.count():
                try:
                    await locator.set_input_files(file_path)
                    await self.human_delay()
                    return True
                except Exception as exc:  # noqa: BLE001
                    logger.debug("playwright_upload_selector_failed selector=%s error=%s", selector, exc)
        return False

    async def screenshot(self, page: Page, *, stem: str) -> str:
        screenshot_dir = Path(self.config.screenshot_dir)
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        path = screenshot_dir / f"{stem}_{timestamp}.png"
        await page.screenshot(path=str(path), full_page=True)
        return str(path.as_posix())

    async def with_retry(self, operation: Callable[[], Awaitable[T]]) -> T:
        retries = max(0, int(self.config.retries))
        attempt = 0
        last_exc: Exception | None = None
        while attempt <= retries:
            try:
                return await operation()
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                logger.warning(
                    "playwright_operation_retry attempt=%s retries=%s error=%s",
                    attempt + 1,
                    retries + 1,
                    exc,
                )
                await self.human_delay(500, 1200)
                attempt += 1
        assert last_exc is not None
        raise last_exc
