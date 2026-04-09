"""
Shared repository query utilities.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession


async def fetch_with_relations(db: AsyncSession, stmt):
    """
    Execute a statement and return unique scalar ORM rows with eager-loaded relations.
    """
    result = await db.execute(stmt)
    return result.scalars().unique().all()
