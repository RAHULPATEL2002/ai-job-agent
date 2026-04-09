"""
Base interfaces and shared utilities for external job sources.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
import re
from typing import TypedDict


class NormalizedJob(TypedDict):
    title: str
    company: str
    description: str
    location: str | None
    job_url: str
    source: str
    source_base_url: str
    external_id: str | None
    posted_at: datetime | None
    employment_type: str | None
    salary_range: str | None
    search_keyword: str | None
    search_location: str | None


class BaseJobSource(ABC):
    """Base contract for job source adapters."""

    name: str
    base_url: str
    api_url: str

    @abstractmethod
    async def fetch_jobs(self) -> list[NormalizedJob]:
        """Fetch and normalize jobs from the source."""

    @staticmethod
    def clean_text(value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(str(value).split()).strip()
        return cleaned or None

    @staticmethod
    def strip_html(value: str | None) -> str | None:
        cleaned = BaseJobSource.clean_text(value)
        if not cleaned:
            return cleaned
        without_tags = re.sub(r"<[^>]+>", " ", cleaned)
        without_entities = without_tags.replace("&nbsp;", " ").replace("&amp;", "&")
        return BaseJobSource.clean_text(without_entities)
