"""
LinkedIn browser discovery agent.
"""

from __future__ import annotations

from urllib.parse import quote_plus

from playwright.async_api import Error as PlaywrightError

from app.agents.base_agent import BaseAgent


class LinkedInAgent(BaseAgent):
    """Scrape job search listings from LinkedIn."""

    SELECTORS = {
        "listings": [
            "ul.jobs-search__results-list li",
            "div.base-search-card",
        ],
        "title": [
            "h3.base-search-card__title",
            "h3",
        ],
        "company": [
            "h4.base-search-card__subtitle a",
            "h4.base-search-card__subtitle",
        ],
        "location": [
            "span.job-search-card__location",
        ],
        "description": [
            "p.job-search-card__snippet",
            "div.base-search-card__metadata",
        ],
        "job_url": [
            "a.base-card__full-link",
            "a.base-card__link",
        ],
        "posted_at": [
            "time.job-search-card__listdate--new",
            "time.job-search-card__listdate",
            "time",
        ],
    }

    def __init__(self):
        super().__init__(name="LinkedIn", base_url="https://www.linkedin.com/jobs")

    def _build_search_url(self, keyword: str, location: str) -> str:
        return (
            f"{self.base_url}/search?"
            f"keywords={quote_plus(keyword)}&location={quote_plus(location)}"
        )

    async def search_jobs(self, keyword: str, location: str) -> list[dict]:
        url = self._build_search_url(keyword, location)
        jobs: list[dict] = []
        self.logger.info(
            "agent_search_started agent=%s keyword=%s location=%s",
            self.name,
            keyword,
            location,
        )

        async with self.browser_page() as page:
            if not await self.safe_navigate(page, url):
                return jobs

            if not await self.wait_for_any_selector(page, self.SELECTORS["listings"]):
                self.logger.warning(
                    "agent_listings_timeout agent=%s keyword=%s location=%s",
                    self.name,
                    keyword,
                    location,
                )
                return jobs

            cards = await self.find_listings(page, self.SELECTORS["listings"])
            for card in cards[: self.max_listings]:
                try:
                    parsed = await self.parse_job(card)
                    if parsed.get("title") and parsed.get("company") and parsed.get("job_url"):
                        jobs.append(parsed)
                except Exception as exc:  # noqa: BLE001
                    self.logger.warning("agent_parse_error agent=%s error=%s", self.name, exc)
                finally:
                    await self.apply_rate_limit()

        self.logger.info("agent_search_completed agent=%s discovered=%s", self.name, len(jobs))
        return jobs

    async def parse_job(self, page) -> dict:
        try:
            title = await self.extract_text(page, self.SELECTORS["title"])
            company = await self.extract_text(page, self.SELECTORS["company"])
            location = await self.extract_text(page, self.SELECTORS["location"])
            description = await self.extract_text(page, self.SELECTORS["description"])
            job_url = await self.extract_attr(page, self.SELECTORS["job_url"], "href")
            job_url = self.to_absolute_url(self.base_url, job_url)

            return {
                "title": title,
                "company": company,
                "location": location,
                "description": description or self.fallback_description(title, company),
                "job_url": job_url,
                "posted_at": self.utcnow_iso(),
            }
        except PlaywrightError as exc:
            self.logger.warning("agent_parse_job_playwright_error agent=%s error=%s", self.name, exc)
            return {}
