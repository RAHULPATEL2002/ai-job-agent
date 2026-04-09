"""
Generic job scraper implementation.
Uses Playwright for dynamic content.
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime

from playwright.async_api import async_playwright, Page

from app.scrapers.base_scraper import BaseScraper

logger = logging.getLogger(__name__)


class GenericJobScraper(BaseScraper):
    """Generic job scraper using Playwright."""

    def __init__(
        self,
        base_url: str,
        name: str,
        selectors: Dict[str, str],
        pagination_type: str = "offset",
    ):
        super().__init__(base_url, name)
        self.selectors = selectors  # CSS selectors for page elements
        self.pagination_type = pagination_type
        self.page: Optional[Page] = None
        self.browser = None

    async def _init_browser(self):
        """Initialize Playwright browser."""
        if not self.browser:
            playwright = await async_playwright().start()
            self.browser = await playwright.chromium.launch()

    async def scrape(self, page: int = 1) -> List[Dict]:
        """Scrape jobs from site."""
        try:
            await self._init_browser()

            # Build URL with pagination
            url = self._build_url(page)
            logger.info(f"Scraping {self.name}: {url}")

            self.page = await self.browser.new_page()
            await self.page.goto(url, wait_until="networkidle")

            # Wait for job listings to load
            await self.page.wait_for_selector(self.selectors["listing"], timeout=10000)

            # Extract job listings
            jobs = await self._extract_job_listings()
            logger.info(f"Found {len(jobs)} jobs on {self.name}")

            await self.page.close()
            return jobs

        except Exception as e:
            logger.error(f"Error scraping {self.name}: {e}")
            return []

    async def _extract_job_listings(self) -> List[Dict]:
        """Extract individual job listings from page."""
        jobs = []
        try:
            # Get all job elements
            job_elements = await self.page.query_selector_all(self.selectors["listing"])

            for element in job_elements:
                try:
                    job_data = await self._extract_job_data(element)
                    if self.validate_job_data(job_data):
                        jobs.append(job_data)
                except Exception as e:
                    logger.warning(f"Error extracting job data: {e}")
                    continue

            return jobs

        except Exception as e:
            logger.error(f"Error extracting listings: {e}")
            return []

    async def _extract_job_data(self, element) -> Dict:
        """Extract job data from single listing element."""
        job_data = {
            "title": await self._get_text(element, self.selectors["title"]),
            "company": await self._get_text(element, self.selectors["company"]),
            "description": await self._get_text(element, self.selectors["description"]),
            "location": await self._get_text(element, self.selectors.get("location", "")),
            "job_url": await self._get_attribute(element, self.selectors.get("link", "a"), "href"),
            "posted_at": datetime.utcnow(),
        }
        return job_data

    async def _get_text(self, element, selector: str) -> str:
        """Get text content from selector."""
        if not selector:
            return ""
        try:
            sub_element = await element.query_selector(selector)
            if sub_element:
                return await sub_element.text_content()
        except Exception:
            pass
        return ""

    async def _get_attribute(self, element, selector: str, attribute: str) -> str:
        """Get attribute value from selector."""
        if not selector:
            return ""
        try:
            sub_element = await element.query_selector(selector)
            if sub_element:
                return await sub_element.get_attribute(attribute)
        except Exception:
            pass
        return ""

    def _build_url(self, page: int) -> str:
        """Build URL with pagination."""
        separator = "&" if "?" in self.base_url else "?"
        if self.pagination_type == "offset":
            offset = (page - 1) * 20  # Assume 20 per page
            return f"{self.base_url}{separator}offset={offset}"
        elif self.pagination_type == "cursor":
            return f"{self.base_url}{separator}cursor={self._get_cursor(page)}"
        else:  # page-based
            return f"{self.base_url}{separator}page={page}"

    def _get_cursor(self, page: int) -> str:
        """Get cursor for cursor-based pagination."""
        # Implement based on site requirements
        return f"page_{page}"

    async def parse_job_details(self, url: str) -> Optional[Dict]:
        """Parse detailed job information from URL."""
        try:
            await self._init_browser()
            page = await self.browser.new_page()
            await page.goto(url, wait_until="networkidle")

            # Extract additional details
            full_description = await page.text_content()

            await page.close()

            return {"url": url, "full_description": full_description}

        except Exception as e:
            logger.error(f"Error parsing job details: {e}")
            return None

    async def close(self):
        """Close browser."""
        if self.browser:
            await self.browser.close()
            self.browser = None
