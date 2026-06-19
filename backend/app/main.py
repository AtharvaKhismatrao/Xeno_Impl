"""FastAPI application factory.

Serves the JSON API under ``/api`` and the static single-page frontend at ``/``,
so the whole product ships as one deployable artifact.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import settings
from .database import init_db
from .routers import config as config_router
from .routers import health, jobs, uploads


def create_app() -> FastAPI:
    # Create tables eagerly so the app is usable immediately (idempotent).
    init_db()

    app = FastAPI(
        title="Sentinel — Transaction Data Validation API",
        description="Upload, validate, clean and chunk transaction CSVs with "
                    "configurable, country-aware rules.",
        version=__version__,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api_prefix = "/api"
    app.include_router(health.router, prefix=api_prefix)
    app.include_router(config_router.router, prefix=api_prefix)
    app.include_router(uploads.router, prefix=api_prefix)
    app.include_router(jobs.router, prefix=api_prefix)

    # Serve the static SPA last so it does not shadow the API routes.
    if settings.frontend_dir.exists():
        app.mount("/", StaticFiles(directory=str(settings.frontend_dir), html=True),
                  name="frontend")

    return app


app = create_app()
