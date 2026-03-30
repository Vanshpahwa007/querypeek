import csv
import json
import io
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from app.db import get_pool

router = APIRouter(prefix="/api", tags=["query"])

BLOCKED = ("drop", "truncate", "delete", "alter", "create", "insert", "update", "grant", "revoke")


class QueryBody(BaseModel):
    sql: str


class ExportBody(BaseModel):
    sql: str
    format: str = "csv"   # "csv" | "json"
    filename: str = "export"


def _is_safe(sql: str) -> bool:
    lower = sql.strip().lower()
    return not any(lower.startswith(w) for w in BLOCKED)


@router.post("/run_query")
async def run_query(body: QueryBody):
    sql = body.sql.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="Empty query")
    if not _is_safe(sql):
        raise HTTPException(status_code=403, detail="Only SELECT queries are permitted in the query runner.")

    try:
        async with get_pool().connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(sql)
                if cur.description:
                    cols = [d[0] for d in cur.description]
                    rows = await cur.fetchmany(500)   # cap at 500 rows
                    data = []
                    for row in rows:
                        d = {}
                        for k, v in zip(cols, row):
                            if not isinstance(v, (str, int, float, bool, type(None))):
                                v = str(v)
                            d[k] = v
                        data.append(d)
                    return {"rows": data, "count": len(data), "affected": None}
                else:
                    await conn.commit()
                    return {"rows": [], "count": 0, "affected": cur.rowcount}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/export")
async def export(body: ExportBody):
    sql = body.sql.strip()
    if not sql:
        raise HTTPException(status_code=400, detail="Empty query")
    if not _is_safe(sql):
        raise HTTPException(status_code=403, detail="Only SELECT queries can be exported.")

    try:
        async with get_pool().connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(sql)
                if not cur.description:
                    raise HTTPException(status_code=400, detail="Query returned no columns.")
                cols = [d[0] for d in cur.description]
                rows = await cur.fetchall()

        def _serialise(v):
            if isinstance(v, (str, int, float, bool, type(None))):
                return v
            return str(v)

        records = [dict(zip(cols, [_serialise(v) for v in row])) for row in rows]

        if body.format == "json":
            content = json.dumps(records, indent=2, default=str)
            media   = "application/json"
            ext     = "json"
        else:
            buf = io.StringIO()
            writer = csv.DictWriter(buf, fieldnames=cols)
            writer.writeheader()
            writer.writerows(records)
            content = buf.getvalue()
            media   = "text/csv"
            ext     = "csv"

        filename = f"{body.filename}.{ext}"
        return StreamingResponse(
            iter([content]),
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
