from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.ai import ask
from app.db import fetchall

router = APIRouter(prefix="/api/ai", tags=["ai"])


async def _get_full_context() -> str:
    tables = await fetchall("""
        SELECT t.relname AS table_name,
               GREATEST(t.reltuples::BIGINT, 0) AS row_count,
               ROUND(pg_total_relation_size(t.oid)/1048576.0, 2) AS size_mb
        FROM pg_class t
        JOIN pg_namespace n ON n.oid = t.relnamespace
        WHERE n.nspname='public' AND t.relkind='r'
        ORDER BY pg_total_relation_size(t.oid) DESC
    """)

    fks = await fetchall("""
        SELECT kcu.table_name AS from_table, kcu.column_name AS from_col,
               ccu.table_name AS to_table, ccu.column_name AS to_col
        FROM information_schema.table_constraints tc
        JOIN information_schema.key_column_usage kcu
          ON tc.constraint_name = kcu.constraint_name AND tc.table_schema = kcu.table_schema
        JOIN information_schema.constraint_column_usage ccu
          ON ccu.constraint_name = tc.constraint_name AND ccu.table_schema = tc.table_schema
        WHERE tc.constraint_type='FOREIGN KEY' AND tc.table_schema='public'
    """)

    cols = await fetchall("""
        SELECT table_name, column_name, udt_name
        FROM information_schema.columns
        WHERE table_schema='public'
        ORDER BY table_name, ordinal_position
    """)

    # Build per-table column map
    col_map: dict[str, list[str]] = {}
    for c in cols:
        col_map.setdefault(c["table_name"], []).append(f"{c['column_name']}:{c['udt_name']}")

    lines = ["=== PostgreSQL Schema Context ==="]
    for t in tables:
        tn = t["table_name"]
        col_str = ", ".join(col_map.get(tn, []))
        lines.append(f"TABLE {tn} ({t['row_count']} rows, {t['size_mb']} MB) | cols: {col_str}")

    if fks:
        lines.append("\n=== Foreign Keys ===")
        for fk in fks:
            lines.append(f"{fk['from_table']}.{fk['from_col']} → {fk['to_table']}.{fk['to_col']}")

    return "\n".join(lines)


class AskBody(BaseModel):
    question: str
    context: str = ""   # optional extra context from frontend


@router.post("/ask")
async def ai_ask(body: AskBody):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Question is empty.")

    schema_ctx = await _get_full_context()
    prompt = f"""You are an expert PostgreSQL Data Engineer and Data Analyst assistant embedded in querypeek, a database dashboard tool.

{schema_ctx}

{f"Additional context: {body.context}" if body.context else ""}

User question: {body.question}

Instructions:
- Be concise and practical.
- If generating SQL, use PostgreSQL syntax only and wrap it in ```sql blocks.
- If asked about performance, suggest specific indexes with CREATE INDEX syntax.
- If asked about data quality, reference actual column names and tables from the schema above.
- Never hallucinate table or column names — only use what is listed above.
"""
    try:
        answer = await ask(prompt)
        return {"answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/recommend")
async def ai_recommend():
    """Auto-fire on page load — returns proactive DBA insights."""
    schema_ctx = await _get_full_context()

    # Also grab index info
    indexes = await fetchall("""
        SELECT tablename, indexname, indexdef
        FROM pg_indexes
        WHERE schemaname='public'
        ORDER BY tablename
    """)
    idx_lines = [f"{ix['tablename']}: {ix['indexname']}" for ix in indexes]
    idx_ctx   = "\n".join(idx_lines) if idx_lines else "No indexes found."

    prompt = f"""You are a senior PostgreSQL DBA reviewing a database for a data engineering team.

{schema_ctx}

Existing indexes:
{idx_ctx}

Tasks:
1. Identify up to 3 tables that likely need indexes (look for FK columns without indexes, large tables).
2. Flag any data quality concerns (nullable PKs, missing FK constraints, suspiciously large/small tables).
3. Suggest one query optimisation tip based on the schema.

Format your response as JSON with this exact structure:
{{
  "index_suggestions": [
    {{"table": "...", "column": "...", "reason": "...", "sql": "CREATE INDEX ..."}}
  ],
  "data_quality": [
    {{"severity": "warning|info", "message": "..."}}
  ],
  "optimisation_tip": "..."
}}
Return only valid JSON, no markdown, no extra text.
"""
    try:
        raw = await ask(prompt)
        import json, re
        clean = re.sub(r"^```json|```$", "", raw.strip(), flags=re.MULTILINE).strip()
        data  = json.loads(clean)
        return data
    except Exception:
        return {
            "index_suggestions": [],
            "data_quality": [{"severity": "info", "message": "Could not generate recommendations."}],
            "optimisation_tip": "",
        }
