from fastapi import APIRouter, HTTPException
from app.db import fetchall

router = APIRouter(prefix="/api", tags=["schema"])


@router.get("/schema/{table_name}")
async def schema(table_name: str):
    cols = await fetchall("""
        SELECT
            c.column_name                                       AS col,
            c.udt_name                                          AS type,
            c.is_nullable                                       AS nullable,
            c.column_default                                    AS default,
            COALESCE(
                CASE WHEN pk.column_name IS NOT NULL THEN 'PRI' END,
                CASE WHEN uq.column_name IS NOT NULL THEN 'UNI' END,
                CASE WHEN fk.column_name IS NOT NULL THEN 'MUL' END,
                ''
            )                                                   AS key
        FROM information_schema.columns c
        LEFT JOIN (
            SELECT kcu.column_name FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
            WHERE tc.table_name = %s AND tc.constraint_type = 'PRIMARY KEY' AND tc.table_schema = 'public'
        ) pk ON pk.column_name = c.column_name
        LEFT JOIN (
            SELECT kcu.column_name FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
            WHERE tc.table_name = %s AND tc.constraint_type = 'UNIQUE' AND tc.table_schema = 'public'
        ) uq ON uq.column_name = c.column_name
        LEFT JOIN (
            SELECT kcu.column_name FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
            WHERE tc.table_name = %s AND tc.constraint_type = 'FOREIGN KEY' AND tc.table_schema = 'public'
        ) fk ON fk.column_name = c.column_name
        WHERE c.table_name = %s AND c.table_schema = 'public'
        ORDER BY c.ordinal_position
    """, (table_name, table_name, table_name, table_name))

    if not cols:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' not found")
    return {"columns": cols}


@router.get("/preview/{table_name}")
async def preview(table_name: str, limit: int = 50):
    # Validate table exists in public schema before interpolating
    exists = await fetchall(
        "SELECT 1 FROM information_schema.tables WHERE table_name=%s AND table_schema='public'",
        (table_name,)
    )
    if not exists:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' not found")

    rows = await fetchall(f'SELECT * FROM "{table_name}" LIMIT %s', (limit,))
    # Serialise non-primitive types
    for row in rows:
        for k, v in row.items():
            if not isinstance(v, (str, int, float, bool, type(None))):
                row[k] = str(v)
    return {"rows": rows, "count": len(rows)}


@router.get("/column_stats/{table_name}")
async def column_stats(table_name: str):
    exists = await fetchall(
        "SELECT 1 FROM information_schema.tables WHERE table_name=%s AND table_schema='public'",
        (table_name,)
    )
    if not exists:
        raise HTTPException(status_code=404, detail=f"Table '{table_name}' not found")

    cols = await fetchall("""
        SELECT column_name, udt_name AS data_type
        FROM information_schema.columns
        WHERE table_name=%s AND table_schema='public'
        ORDER BY ordinal_position
    """, (table_name,))

    stats = []
    for col in cols:
        col_name  = col["column_name"]
        data_type = col["data_type"]
        base = await fetchall(f"""
            SELECT
                COUNT(*)                                        AS total,
                COUNT("{col_name}")                             AS non_null,
                COUNT(*) - COUNT("{col_name}")                  AS null_count,
                COUNT(DISTINCT "{col_name}")                    AS unique_count
            FROM "{table_name}"
        """)
        b = base[0] if base else {}
        total       = int(b.get("total", 0))
        non_null    = int(b.get("non_null", 0))
        null_count  = int(b.get("null_count", 0))
        unique_count= int(b.get("unique_count", 0))
        null_pct    = round(100.0 * null_count / total, 1) if total else 0.0
        unique_pct  = round(100.0 * unique_count / non_null, 1) if non_null else 0.0

        numeric_stats = None
        top_values    = None

        numeric_types = {"int4","int8","int2","float4","float8","numeric","money"}
        if data_type in numeric_types:
            ns = await fetchall(f"""
                SELECT
                    MIN("{col_name}"::NUMERIC)  AS min_val,
                    MAX("{col_name}"::NUMERIC)  AS max_val,
                    AVG("{col_name}"::NUMERIC)  AS avg_val,
                    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY "{col_name}"::NUMERIC) AS median
                FROM "{table_name}"
                WHERE "{col_name}" IS NOT NULL
            """)
            if ns:
                n = ns[0]
                numeric_stats = {
                    "min":    float(n["min_val"])    if n["min_val"]    is not None else None,
                    "max":    float(n["max_val"])    if n["max_val"]    is not None else None,
                    "avg":    round(float(n["avg_val"]), 2) if n["avg_val"] is not None else None,
                    "median": float(n["median"])     if n["median"]     is not None else None,
                }
        else:
            tv = await fetchall(f"""
                SELECT "{col_name}"::TEXT AS val, COUNT(*) AS cnt
                FROM "{table_name}"
                WHERE "{col_name}" IS NOT NULL
                GROUP BY "{col_name}"
                ORDER BY cnt DESC
                LIMIT 5
            """)
            top_values = [{"value": str(r["val"]), "count": int(r["cnt"])} for r in tv]

        stats.append({
            "column":        col_name,
            "data_type":     data_type,
            "total":         total,
            "non_null":      non_null,
            "null_count":    null_count,
            "null_pct":      null_pct,
            "unique_count":  unique_count,
            "unique_pct":    unique_pct,
            "numeric_stats": numeric_stats,
            "top_values":    top_values,
        })

    return {"table": table_name, "stats": stats}


@router.get("/er_diagram")
async def er_diagram():
    """Return tables + FK relationships for ER diagram rendering."""
    tables = await fetchall("""
        SELECT table_name FROM information_schema.tables
        WHERE table_schema='public' AND table_type='BASE TABLE'
        ORDER BY table_name
    """)

    columns = await fetchall("""
        SELECT table_name, column_name, udt_name AS data_type,
               is_nullable, column_default,
               CASE WHEN column_default LIKE 'nextval%%' THEN TRUE ELSE FALSE END AS is_serial
        FROM information_schema.columns
        WHERE table_schema='public'
        ORDER BY table_name, ordinal_position
    """)

    pks = await fetchall("""
        SELECT kcu.table_name, kcu.column_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu
          ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
        WHERE tc.constraint_type='PRIMARY KEY' AND tc.table_schema='public'
    """)

    fks = await fetchall("""
        SELECT
            kcu.table_name        AS from_table,
            kcu.column_name       AS from_col,
            ccu.table_name        AS to_table,
            ccu.column_name       AS to_col,
            tc.constraint_name
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu
          ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
        JOIN information_schema.constraint_column_usage ccu
          ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
        WHERE tc.constraint_type='FOREIGN KEY' AND tc.table_schema='public'
    """)

    pk_set = {(r["table_name"], r["column_name"]) for r in pks}

    tables_map: dict[str, list] = {t["table_name"]: [] for t in tables}
    for c in columns:
        tn = c["table_name"]
        if tn in tables_map:
            tables_map[tn].append({
                "name":     c["column_name"],
                "type":     c["data_type"],
                "nullable": c["is_nullable"] == "YES",
                "pk":       (tn, c["column_name"]) in pk_set,
            })

    return {
        "tables":        [{"name": k, "columns": v} for k, v in tables_map.items()],
        "foreign_keys":  fks,
    }
