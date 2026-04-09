"""
Base scraping agent with shared Playwright helpers.
"""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncIterator
from urllib.parse import urljoin

from playwright.async_api import (
    Error as PlaywrightError,
    Page,
    TimeoutError as PlaywrightTimeoutError,
    async_playwright,
)

from app.core.config import get_settings
from app.core.logging import get_logger


class BaseAgent(ABC):
    """Base class for site-specific job discovery agents."""

    def __init__(
        self,
        name: str,
        base_url: str,
        *,
        timeout_ms: int | None = None,
        rate_limit_delay_seconds: float | None = None,
        max_listings: int | None = None,
        headless: bool | None = None,
    ):
        settings = get_settings()
        self.name = name
        self.base_url = base_url
        self.timeout_ms = timeout_ms or settings.DISCOVERY_TIMEOUT_MS
        self.rate_limit_delay_seconds = (
            rate_limit_delay_seconds
            if rate_limit_delay_seconds is not None
            else settings.DISCOVERY_RATE_LIMIT_DELAY_SECONDS
        )
        self.max_listings = max_listings or settings.DISCOVERY_MAX_LISTINGS_PER_AGENT
        self.headless = settings.DISCOVERY_BROWSER_HEADLESS if headless is None else headless
        self.logger = get_logger(f"{__name__}.{self.__class__.__name__}")

    @abstractmethod
    async def search_jobs(self, keyword: str, location: str) -> list[dict]:
        """Search jobs and return normalized dict payloads."""

    @abstractmethod
    async def parse_job(self, page: Any) -> dict:
        """Parse a single listing element into a normalized job payload."""

    async def apply_rate_limit(self) -> None:
        """Basic delay between parsing calls to avoid burst scraping."""
        if self.rate_limit_delay_seconds > 0:
            await asyncio.sleep(self.rate_limit_delay_seconds)

    @asynccontextmanager
    async def browser_page(self) -> AsyncIterator[Page]:
        """
        Open a Playwright page with consistent timeout defaults.
        Browser/context/page are always closed safely.
        """
        playwright = await async_playwright().start()
        browser = None
        context = None
        page = None
        try:
            browser = await playwright.chromium.launch(headless=self.headless)
            context = await browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/121.0.0.0 Safari/537.36"
                )
            )
            page = await context.new_page()
            page.set_default_timeout(self.timeout_ms)
            page.set_default_navigation_timeout(self.timeout_ms)
            yield page
        finally:
            if page:
                await page.close()
            if context:
                await context.close()
            if browser:
                await browser.close()
            await playwright.stop()

    async def safe_navigate(self, page: Page, url: str) -> bool:
        """Navigate with timeout/error handling."""
        try:
            await page.goto(url, wait_until="domcontentloaded")
            return True
        except PlaywrightTimeoutError:
            self.logger.warning(
                "agent_navigation_timeout agent=%s url=%s timeout_ms=%s",
                self.name,
                url,
                self.timeout_ms,
            )
            return False
        except PlaywrightError as exc:
            self.logger.warning(
                "agent_navigation_error agent=%s url=%s error=%s",
                self.name,
                url,
                exc,
            )
            return False

    async def extract_text(
        self,
        scope: Any,
        selectors: list[str],
        *,
        default: str | None = None,
    ) -> str | None:
        """Try selectors in order and return first non-empty text."""
        for selector in selectors:
            if not selector:
                continue
            try:
                element = await scope.query_selector(selector)
                if element is None:
                    continue
                value = await element.text_content()
                cleaned = self.clean_text(value)
                if cleaned:
                    return cleaned
            except PlaywrightError:
                continue
        return default

    async def extract_attr(
        self,
        scope: Any,
        selectors: list[str],
        attr: str,
        *,
        default: str | None = None,
    ) -> str | None:
        """Try selectors in order and return first non-empty attribute."""
        for selector in selectors:
            if not selector:
                continue
            try:
                element = await scope.query_selector(selector)
                if element is None:
                    continue
                value = await element.get_attribute(attr)
                cleaned = self.clean_text(value)
                if cleaned:
                    return cleaned
            except PlaywrightError:
                continue
        return default

    async def find_listings(self, page: Page, selectors: list[str]) -> list[Any]:
        """Try multiple listing selectors and return first successful result."""
        for selector in selectors:
            if not selector:
                continue
            try:
                listings = await page.query_selector_all(selector)
                if listings:
                    return listings
            except PlaywrightError:
                continue
        return []

    async def wait_for_any_selector(self, page: Page, selectors: list[str]) -> bool:
        """Wait until any selector becomes available."""
        for selector in selectors:
            if not selector:
                continue
            try:
                await page.wait_for_selector(selector, timeout=self.timeout_ms)
                return True
            except (PlaywrightTimeoutError, PlaywrightError):
                continue
        return False

    @staticmethod
    def clean_text(value: str | None) -> str | None:
        """Normalize whitespace and trim."""
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned or None

    @staticmethod
    def to_absolute_url(base_url: str, value: str | None) -> str | None:
        """Convert relative href to absolute URL."""
        if not value:
            return None
        return urljoin(base_url, value)

    @staticmethod
    def utcnow_iso() -> str:
        """Current UTC timestamp in ISO format."""
        return datetime.now(timezone.utc).isoformat()

    def fallback_description(self, title: str | None, company: str | None) -> str:
        """Create a safe non-empty description fallback for ingestion."""
        title_text = title or "unknown role"
        company_text = company or "unknown company"
        return (
            f"Discovered {title_text} at {company_text} via {self.name}. "
            "Open source listing for full details."
        )
