"""
Embedding utilities for semantic similarity and pgvector search.
"""

import hashlib
import logging
import struct
from typing import List, Optional

import numpy as np
from openai import AsyncOpenAI
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Semantic embedding service with OpenAI primary + deterministic fallback."""

    def __init__(self):
        settings = get_settings()
        self.settings = settings
        self.dimension = settings.EMBEDDING_DIMENSION
        self._client = (
            AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            if settings.OPENAI_API_KEY
            else None
        )

    async def encode_text(self, text: str) -> List[float]:
        """Encode text into embedding vector."""
        if not text or not text.strip():
            return [0.0] * self.dimension

        cleaned = text.strip()
        if self._client is None:
            return self._deterministic_fallback(cleaned)

        try:
            response = await self._client.embeddings.create(
                model=self.settings.EMBEDDING_MODEL,
                input=cleaned,
            )
            embedding = response.data[0].embedding
            if len(embedding) != self.dimension:
                logger.warning(
                    "embedding_dimension_mismatch expected=%s got=%s",
                    self.dimension,
                    len(embedding),
                )
                return self._resize_vector(embedding)
            return embedding
        except Exception:
            logger.exception("openai_embedding_error_using_fallback")
            return self._deterministic_fallback(cleaned)

    async def encode_batch(self, texts: List[str]) -> List[List[float]]:
        """Encode multiple texts into embeddings."""
        if not texts:
            return []
        return [await self.encode_text(text) for text in texts]

    @staticmethod
    def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        v1 = np.array(vec1)
        v2 = np.array(vec2)
        v1_norm = v1 / (np.linalg.norm(v1) + 1e-10)
        v2_norm = v2 / (np.linalg.norm(v2) + 1e-10)
        return float(np.dot(v1_norm, v2_norm))

    def _deterministic_fallback(self, text: str) -> List[float]:
        """
        Deterministic hash-based fallback vector.
        Keeps offline/dev behavior stable with the same vector dimension.
        """
        values: list[float] = []
        seed = text.encode("utf-8")
        counter = 0
        while len(values) < self.dimension:
            digest = hashlib.sha256(seed + counter.to_bytes(4, "big")).digest()
            for i in range(0, len(digest), 4):
                if len(values) >= self.dimension:
                    break
                chunk = digest[i : i + 4]
                integer = struct.unpack(">I", chunk)[0]
                # Map to [-1, 1].
                values.append((integer / 2**31) - 1.0)
            counter += 1
        return values

    def _resize_vector(self, vector: List[float]) -> List[float]:
        if len(vector) >= self.dimension:
            return vector[: self.dimension]
        return vector + [0.0] * (self.dimension - len(vector))


_embedding_service: Optional[EmbeddingService] = None


def get_embedding_service() -> EmbeddingService:
    """Get or create embedding service singleton."""
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service


async def find_similar_jobs(
    session: AsyncSession,
    embedding: List[float],
    limit: int = 20,
    similarity_threshold: float = 0.3,
) -> List[tuple]:
    """Find similar jobs with pgvector cosine distance search."""
    from app.models import Job

    cosine_distance = Job.embedding.cosine_distance(embedding)
    similarity_score = (1 - cosine_distance).label("similarity")

    query = (
        select(Job.id, similarity_score)
        .where(
            and_(
                Job.embedding.isnot(None),
                Job.is_active.is_(True),
                (1 - cosine_distance) >= similarity_threshold,
            )
        )
        .order_by(similarity_score.desc())
        .limit(limit)
    )

    result = await session.execute(query)
    return result.all()
