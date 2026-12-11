"""PIGGY VAULT V2.0 — FastAPI single-origin application entrypoint."""
from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from backend.app.api.v1 import api_v1_router
from backend.app.core.config import ROOT_DIR, settings
from backend.app.core.exceptions import AppError
from backend.app.core.logging import logger
from backend.app.database.connection import AsyncSessionLocal
from backend.app.integrations.redis.client import redis_manager
from backend.app.middleware.security import (
    SecurityHeadersAndCorrelationMiddleware,
    app_error_handler,
    unhandled_error_handler,
)

FRONTEND_DIR = ROOT_DIR / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    base_url = settings.APP_BASE_URL.rstrip("/") or f"http://localhost:{settings.APP_PORT}"
    api_prefix = settings.API_PREFIX.rstrip("/")

    db_status = "FAILED"
    t0 = time.perf_counter()
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT 1"))
        db_ms = round((time.perf_counter() - t0) * 1000)
        db_status = f"CONNECTED ({db_ms}ms)"
        logger.info("Database connected (%dms)", db_ms, extra={"operation": "db.connect"})
    except Exception as exc:
        db_status = f"FAILED ({type(exc).__name__})"
        logger.error("Database connection FAILED (%s): %s", type(exc).__name__, exc, extra={"operation": "db.connect"})

    t1 = time.perf_counter()
    redis_ok = await redis_manager.ping()
    redis_ms = round((time.perf_counter() - t1) * 1000)
    if redis_ok:
        redis_status = f"CONNECTED ({redis_ms}ms)"
        logger.info("Redis connected (%dms)", redis_ms, extra={"operation": "redis.connect"})
    else:
        redis_status = "FAILED (local fallback active)"
        logger.warning("Redis connection FAILED; using local fallback", extra={"operation": "redis.connect"})

    email_status = (
        f"ENABLED ({settings.BREVO_SENDER_NAME} <{settings.BREVO_SENDER_EMAIL}>)"
        if settings.EMAIL_ENABLED and settings.BREVO_API_KEY
        else "DISABLED / NOT CONFIGURED"
    )

    startup_lines = [
        f"  Database       : {db_status}",
        f"  Redis          : {redis_status}",
        f"  Email (Brevo)  : {email_status}",
        f"  Algorand Net   : {settings.ALGORAND_NETWORK.upper()}",
        f"  App / Frontend : {base_url}/",
        f"  Login Page     : {base_url}/login",
        f"  Health (Live)  : {base_url}{api_prefix}/health/live",
        f"  Health (Ready) : {base_url}{api_prefix}/health/ready",
        f"  Public Config  : {base_url}{api_prefix}/config/public",
    ]
    if not settings.is_production:
        startup_lines.append(f"  API Docs       : {base_url}/api/docs")
    print(f"\n=== {settings.APP_NAME} v{settings.APP_VERSION} ({settings.APP_ENV}) Startup Status ===\n" + "\n".join(startup_lines) + "\n", flush=True)
    try:
        yield
    finally:
        await redis_manager.close()
    logger.info("Shutting down %s", settings.APP_NAME, extra={"operation": "app.shutdown"})


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    docs_url="/api/docs" if not settings.is_production else None,
    redoc_url=None,
    openapi_url="/api/openapi.json" if not settings.is_production else None,
    lifespan=lifespan,
)

app.add_middleware(SecurityHeadersAndCorrelationMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-CSRF-Token", "X-Request-ID", "Last-Event-ID"],
)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)

app.include_router(api_v1_router, prefix=settings.API_PREFIX)

# Serve ONLY explicit static frontend subdirectories (never project root or .env)
for folder_name in ("css", "js", "assets", "vendor", "components", "pages", "layouts"):
    target_dir = FRONTEND_DIR / folder_name
    if target_dir.exists():
        app.mount(f"/{folder_name}", StaticFiles(directory=str(target_dir)), name=folder_name)


@app.get("/api/{full_path:path}", include_in_schema=False)
async def missing_api_route(full_path: str):
    """Never return HTML fallback for missing API routes."""
    return JSONResponse(
        status_code=404,
        content={"error": {"code": "NOT_FOUND", "message": "API endpoint not found."}},
    )


@app.get("/", include_in_schema=False)
@app.get("/login", include_in_schema=False)
@app.get("/register", include_in_schema=False)
@app.get("/investor/{subpath:path}", include_in_schema=False)
@app.get("/admin/{subpath:path}", include_in_schema=False)
async def serve_spa_shell(request: Request, subpath: str = ""):
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return JSONResponse(status_code=404, content={"error": {"code": "NOT_FOUND", "message": "Frontend shell missing."}})
    return FileResponse(str(index_file), media_type="text/html")


@app.get("/{unknown_path:path}", include_in_schema=False)
async def missing_resource(unknown_path: str):
    if "." in Path(unknown_path).name:
        return JSONResponse(status_code=404, content={"error": {"code": "NOT_FOUND", "message": "Static asset not found."}})
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file), media_type="text/html")
    return JSONResponse(status_code=404, content={"error": {"code": "NOT_FOUND", "message": "Resource not found."}})
