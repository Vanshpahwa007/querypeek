import os
from google import genai

_client = None


def init_gemini() -> None:
    global _client
    _client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", ""))


def get_model():
    if _client is None:
        raise RuntimeError("Gemini not initialised")
    return _client


async def ask(prompt: str) -> str:
    response = _client.models.generate_content(
        model="gemini-2.0-flash-lite", contents=prompt
    )
    return response.text


def build_schema_context(tables: list[dict]) -> str:
    return "\n".join(
        f"- {t['table_name']}: {t['row_count']} rows, {t['size_mb']} MB"
        for t in tables
    )