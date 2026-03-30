from fastapi import APIRouter
from app.db import fetchall, fetchone

router = APIRouter(prefix="/api", tags=["overview"])


@router.get("/overview")
async def overview():
    tables = await fetchall("""
        SELECT
            t.relname                          AS table_name,
            GREATEST(t.reltuples::BIGINT, 0)   AS row_count,
            pg_total_relation_size(t.oid)       AS size_bytes,
            ROUND(pg_total_relation_size(t.oid) / 1048576.0, 2) AS size_mb
        FROM pg_class t
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE n.nspname = 'public' AND t.relkind = 'r'
        ORDER BY size_bytes DESC
    """)

    # cast for JSON serialisation
    for t in tables:
        t["row_count"]  = int(t["row_count"])
        t["size_bytes"] = int(t["size_bytes"])
        t["size_mb"]    = float(t["size_mb"])
        t["table_name"] = str(t["table_name"])

    total_rows  = sum(t["row_count"]  for t in tables)
    total_mb    = round(sum(t["size_mb"] for t in tables), 1)

    # pg_stat_bgwriter for cache hit ratio
    stat = await fetchone("""
        SELECT
            ROUND(
                100.0 * sum(heap_blks_hit) /
                NULLIF(sum(heap_blks_hit) + sum(heap_blks_read), 0),
            2) AS cache_hit_pct
        FROM pg_statio_user_tables
    """)
    cache_hit = float(stat["cache_hit_pct"]) if stat and stat["cache_hit_pct"] else 0.0

    # DB size
    db_size = await fetchone("SELECT pg_size_pretty(pg_database_size(current_database())) AS pretty")

    return {
        "table_count": len(tables),
        "total_rows":  total_rows,
        "total_mb":    total_mb,
        "cache_hit_pct": cache_hit,
        "db_size_pretty": db_size["pretty"] if db_size else "—",
        "tables": tables,
    }
