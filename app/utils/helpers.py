"""
Helper utilities.
"""

import logging
from typing import Any, Dict
import json

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """Clean and normalize text."""
    if not text:
        return ""

    # Remove extra whitespace
    text = " ".join(text.split())
    # Trim to reasonable length
    return text[:10000]


def truncate_text(text: str, max_length: int = 5000) -> str:
    """Truncate text to max length."""
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."


def safe_json_loads(json_str: str) -> Dict[str, Any]:
    """Safely load JSON string."""
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON: {e}")
        return {}


def format_match_percentage(score: float) -> str:
    """Format match score as percentage string."""
    percentage = min(100, max(0, score * 100))
    return f"{percentage:.1f}%"


def ensure_list(value: Any) -> list:
    """Ensure value is a list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def batch_list(items: list, batch_size: int) -> list:
    """Split list into batches."""
    return [items[i:i + batch_size] for i in range(0, len(items), batch_size)]
