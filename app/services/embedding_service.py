"""
OpenAI embedding service with retries and production logging.
"""

import asyncio
import hashlib
import logging
import math
import re
import struct

from openai import AsyncOpenAI

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY) if settings.OPENAI_API_KEY else None
_max_retries = 3
_base_backoff_seconds = 1.0
_warned_missing_api_key = False


def _deterministic_fallback_vector(text: str) -> list[float]:
    """
    Deterministic lexical hash embedding for local/offline mode.
    Produces stable vectors where token overlap leads to higher cosine similarity.
    """
    dim = settings.EMBEDDING_DIMENSION
    vector = [0.0] * dim
    tokens = re.findall(r"[a-z0-9+#._-]+", text.lower())
    if not tokens:
        return vector

    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = struct.unpack(">I", digest[:4])[0] % dim
        polarity = -1.0 if (digest[4] & 1) else 1.0
        weight = 1.0 + min(len(token), 20) / 20.0
        vector[index] += polarity * weight

    norm = math.sqrt(sum(value * value for value in vector))
    if norm <= 1e-12:
        return vector
    return [value / norm for value in vector]


async def generate_embedding(text: str) -> list[float]:
    """Generate embedding vector from input text."""
    cleaned = " ".join(text.split()) if text else ""
    if not cleaned:
        return [0.0] * settings.EMBEDDING_DIMENSION

    if _client is None:
        global _warned_missing_api_key
        if not _warned_missing_api_key:
            logger.warning("openai_api_key_missing_using_fallback_embedding")
            _warned_missing_api_key = True
        return _deterministic_fallback_vector(cleaned)

    last_error: Exception | None = None
    for attempt in range(1, _max_retries + 1):
        try:
            response = await _client.embeddings.create(
                model=settings.EMBEDDING_MODEL,
                input=cleaned,
            )
            vector = response.data[0].embedding
            logger.info(
                "embedding_generated model=%s dimension=%s",
                settings.EMBEDDING_MODEL,
                len(vector),
            )
            if len(vector) == settings.EMBEDDING_DIMENSION:
                return vector

            logger.warning(
                "embedding_dimension_mismatch expected=%s got=%s",
                settings.EMBEDDING_DIMENSION,
                len(vector),
            )
            if len(vector) > settings.EMBEDDING_DIMENSION:
                return vector[: settings.EMBEDDING_DIMENSION]
            return vector + [0.0] * (settings.EMBEDDING_DIMENSION - len(vector))
        except Exception as exc:
            last_error = exc
            if attempt == _max_retries:
                break
            backoff = _base_backoff_seconds * (2 ** (attempt - 1))
            logger.warning(
                "embedding_retry attempt=%s backoff_seconds=%.2f error=%s",
                attempt,
                backoff,
                exc,
            )
            await asyncio.sleep(backoff)

    logger.exception("embedding_generation_failed_using_fallback")
    if last_error is not None:
        logger.error("embedding_last_error=%s", last_error)
    return _deterministic_fallback_vector(cleaned)
