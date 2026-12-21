"""Roleprint API entry point."""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

import app.models  # noqa: F401  (register all tables)
from app.api.v1.router import api_router
from app.core import metrics
from app.core.config import get_settings
from app.core.security import constant_time_equals
from app.core.database import SessionLocal
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.modules.documents import storage
from app.modules.templates.service import sync_templates

log = logging.getLogger("roleprint")


@asynccontextmanager
async def lifespan(_: FastAPI):
    s = get_settings()
    configure_logging(s.is_production)
    storage.ensure_dirs()
    try:
        with SessionLocal() as db:
            sync_templates(db)
    except Exception:
        # Tables may not exist before the first migration; readiness reports it.
        log.warning("Template sync skipped (run `alembic upgrade head`).")
    log.info("Roleprint API %s started (env=%s, db=%s)", s.app_version, s.app_env, "sqlite" if s.is_sqlite else "postgresql")
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="Roleprint API",
        version=s.app_version,
        lifespan=lifespan,
        docs_url=None if s.is_production else "/api/docs",
        openapi_url=None if s.is_production else "/api/openapi.json",
    )
    register_exception_handlers(app)

    if s.cors_origins:
        app.add_middleware(
            CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-CSRF-Token"],
        )

    @app.middleware("http")
    async def security_and_logging(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        start = time.perf_counter()
        response = await call_next(request)
        # Label by route template (low cardinality, no ids). Included routers report paths without /api/v1.
        template = getattr(request.scope.get("route"), "path", "unmatched")
        if request.url.path.startswith("/api/v1/") and not template.startswith("/api/"):
            template = "/api/v1" + template
        metrics.observe(request.method, template, response.status_code, time.perf_counter() - start)
        response.headers["X-Request-ID"] = rid
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        # Path and status only: never log bodies, query strings or cookies.
        log.info(
            "%s %s %s", request.method, request.url.path, response.status_code,
            extra={"request_id": rid, "method": request.method, "path": request.url.path,
                   "status": response.status_code, "duration_ms": round((time.perf_counter() - start) * 1000, 1)},
        )
        return response

    @app.get("/metrics", include_in_schema=False)
    def prometheus_metrics(request: Request):
        token = get_settings().metrics_token
        auth = request.headers.get("authorization", "")
        if not token or not constant_time_equals(auth, f"Bearer {token}"):
            return JSONResponse({"error": {"code": "not_found", "message": "Not found."}}, status_code=404)
        from fastapi.responses import PlainTextResponse

        return PlainTextResponse(metrics.render(), media_type="text/plain; version=0.0.4")

    @app.get("/health/live", tags=["health"])
    def live():
        return {"status": "ok"}

    @app.get("/health/ready", tags=["health"])
    def ready():
        checks = {"database": False, "storage": storage.is_writable()}
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
                db.execute(text("SELECT 1 FROM alembic_version"))
            checks["database"] = True
        except Exception:
            pass
        ok = all(checks.values())
        return JSONResponse(status_code=200 if ok else 503, content={"status": "ok" if ok else "unavailable", "checks": checks})

    app.include_router(api_router)
    return app


app = create_app()
