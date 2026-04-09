"""
Base scraper class for web scraping.
"""

import logging
from abc import ABC, abstractmethod
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """Abstract base scraper class."""

    def __init__(self, base_url: str, name: str):
        self.base_url = base_url
        self.name = name
        self.session = None

    @abstractmethod
    async def scrape(self, page: int = 1) -> List[Dict]:
        """Scrape jobs from site."""
        pass

    @abstractmethod
    async def parse_job_details(self, url: str) -> Optional[Dict]:
        """Parse detailed job information."""
        pass

    async def close(self):
        """Clean up resources."""
        pass

    def validate_job_data(self, job_data: dict) -> bool:
        """Validate scraped job data."""
        required_fields = ["title", "company", "description", "job_url"]
        return all(field in job_data for field in required_fields)
