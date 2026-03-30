import os
from psycopg_pool import AsyncConnectionPool

_pool: AsyncConnectionPool | None = None


def _dsn() -> str:
    return (
        f"host={os.getenv('DB_HOST','localhost')} "
        f"port={os.getenv('DB_PORT','5432')} "
        f"dbname={os.getenv('DB_NAME','postgres')} "
        f"user={os.getenv('DB_USER','postgres')} "
        f"password={os.getenv('DB_PASSWORD','3206')}"
    )


async def init_pool() -> None:
    global _pool
    _pool = AsyncConnectionPool(conninfo=_dsn(), min_size=2, max_size=10, open=False)
    await _pool.open()


async def close_pool() -> None:
    if _pool:
        await _pool.close()


def get_pool() -> AsyncConnectionPool:
    if _pool is None:
        raise RuntimeError("DB pool not initialised")
    return _pool


async def fetchall(sql: str, params: tuple = ()) -> list[dict]:
    async with get_pool().connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, params)
            cols = [d[0] for d in cur.description]
            rows = await cur.fetchall()
            return [dict(zip(cols, r)) for r in rows]


async def fetchone(sql: str, params: tuple = ()) -> dict | None:
    rows = await fetchall(sql, params)
    return rows[0] if rows else None


async def execute(sql: str, params: tuple = ()) -> int:
    async with get_pool().connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(sql, params)
            await conn.commit()
            return cur.rowcount
