from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
import os
from dotenv import load_dotenv

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.db import init_pool, close_pool
    from app.ai import init_gemini
    await init_pool()
    init_gemini()
    yield
    await close_pool()


def create_app() -> FastAPI:
    app = FastAPI(
        title="querypeek",
        description="AI-powered PostgreSQL dashboard for data engineers and analysts.",
        version="2.0.0",
        lifespan=lifespan,
    )

    # Static files
    static_dir = os.path.join(os.path.dirname(__file__), "static")
    if os.path.isdir(static_dir):
        app.mount("/static", StaticFiles(directory=static_dir), name="static")

    templates = Jinja2Templates(directory=os.path.join(os.path.dirname(__file__), "templates"))

    # Register routers
    from app.routes.overview import router as overview_router
    from app.routes.schema   import router as schema_router
    from app.routes.query    import router as query_router
    from app.routes.ai       import router as ai_router

    app.include_router(overview_router)
    app.include_router(schema_router)
    app.include_router(query_router)
    app.include_router(ai_router)

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request):
        db_name = os.getenv("DB_NAME", "postgres")
        return templates.TemplateResponse(request, "index.html", {"db_name": db_name})

    return app
