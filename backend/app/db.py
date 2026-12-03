import os
from urllib.parse import urlparse

import asyncpg

# Supabase's transaction-mode pooler (Supavisor, port 6543) hands each transaction to
# whichever backend connection is free, so named prepared statements created on one
# connection don't exist on the next. asyncpg caches prepared statements by default,
# which breaks under that pooler with "prepared statement ... does not exist" errors.
# Disabling the cache fixes it. The session-mode pooler (port 5432) and direct
# connections keep the cache for a little extra speed.
TRANSACTION_POOLER_PORT = 6543


def get_database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError(
            "DATABASE_URL is not set. Use the Supabase connection pooler URL "
            "(Supabase dashboard -> Connect -> Session pooler)."
        )
    return url


async def create_db_pool(dsn: str | None = None, *, min_size: int = 1, max_size: int = 10) -> asyncpg.Pool:
    dsn = dsn or get_database_url()
    kwargs = {}
    if urlparse(dsn).port == TRANSACTION_POOLER_PORT:
        kwargs["statement_cache_size"] = 0
    return await asyncpg.create_pool(dsn=dsn, min_size=min_size, max_size=max_size, **kwargs)
