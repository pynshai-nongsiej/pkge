from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.routes import (
    assistant,
    auth,
    dashboard,
    discoveries,
    documents,
    entities,
    graph,
    jobs,
    notes,
    search,
    settings as settings_routes,
    timeline,
)
from app.core.config import PROJECT_ROOT, settings
from app.core.logging import configure_logging, get_logger
from app.core.rate_limit import RateLimitMiddleware
from app.database.base import init_db
from app.database.session import SessionLocal
from app.services.jobs import recover_stale_jobs
from app.services.worker import start_worker, stop_worker

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    recovered = recover_stale_jobs()
    if recovered:
        logger.info("Requeued %d stale jobs", recovered)
    start_worker()
    logger.info(
        "%s started | database=%s | graph=%s | llm=%s",
        settings.app_name,
        "sqlite" if settings.is_sqlite else "postgresql",
        "neo4j" if settings.neo4j_uri else "sql",
        settings.llm_provider,
    )
    yield
    await stop_worker()


app = FastAPI(
    title="PKGE — Personal Knowledge Graph Engine",
    description=(
        "Ingest documents and notes, extract entities and evidence-backed relationships, "
        "build a knowledge graph, search semantically, and query it with a grounded assistant."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


app.include_router(auth.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(notes.router, prefix="/api")
app.include_router(entities.router, prefix="/api")
app.include_router(graph.router, prefix="/api")
app.include_router(search.router, prefix="/api")
app.include_router(assistant.router, prefix="/api")
app.include_router(discoveries.router, prefix="/api")
app.include_router(timeline.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
app.include_router(settings_routes.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")


@app.get("/api/health", tags=["system"])
def health() -> dict:
    database_ok = True
    try:
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        finally:
            db.close()
    except Exception:  # noqa: BLE001
        database_ok = False
    return {
        "status": "ok" if database_ok else "degraded",
        "database": database_ok,
        "graph_store": "neo4j" if settings.neo4j_uri else "sql",
        "version": "1.0.0",
    }


@app.get("/api/info", tags=["system"])
def info() -> dict:
    return {
        "name": "PKGE",
        "version": "1.0.0",
        "environment": settings.app_env,
        "docs": "/api/docs",
    }


@app.exception_handler(Exception)
async def unhandled_exception(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_frontend(full_path: str):
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "Not found"})
    index = FRONTEND_DIST / "index.html"
    candidate = FRONTEND_DIST / full_path
    if full_path and candidate.is_file() and FRONTEND_DIST in candidate.resolve().parents:
        return FileResponse(candidate)
    if index.exists():
        return FileResponse(index)
    return JSONResponse(
        status_code=404,
        content={"detail": "Frontend build not found. Run the Vite dev server or `npm run build`."},
    )
