"""
Database utilities — connection pool management and record conversion.

Eliminates duplicated patterns:
  - [dict(r) for r in rows]  (appeared 6+ times)
  - Individual connection creation in send_auto_reply vs get_db dependency
"""

from typing import Any

import asyncpg

from app.config import DB_URL

# Module-level pool (lazily initialized)
_pool: asyncpg.Pool | None = None


async def get_db_pool() -> asyncpg.Pool:
    """Get or create a shared connection pool (replaces per-request connect/close)."""
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DB_URL, min_size=2, max_size=10)
    return _pool


async def get_db():
    """FastAPI dependency — yields a connection from the shared pool."""
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        yield conn


def records_to_dicts(records: list[asyncpg.Record]) -> list[dict[str, Any]]:
    """Convert a list of asyncpg Records to plain dicts.

    Previously duplicated as `[dict(r) for r in rows]` across every endpoint.
    """
    return [dict(r) for r in records]
