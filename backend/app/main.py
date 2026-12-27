"""KaryaTrace FastAPI Application Entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.database import SessionLocal, init_db
from app.routers import (
    auth,
    challans,
    dashboard,
    disputes,
    evidence,
    intelligence,
    materials,
    reconciliation,
    reports,
    search_notifications,
    worker_portal,
    workers,
)
from app.seed import seed_database

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("karyatrace")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing KaryaTrace database schema...")
    init_db()
    with SessionLocal() as db:
        seed_database(db)
    logger.info("KaryaTrace API ready on %s:%s", settings.HOST, settings.PORT)
    yield


app = FastAPI(
    title="KaryaTrace API",
    description=(
        "Track Every Material. Control Every Process. — "
        "Intelligent Manufacturing Material Tracking and Traceability Platform for Indian MSMEs."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


@app.exception_handler(IntegrityError)
async def integrity_error_handler(_request: Request, exc: IntegrityError):
    logger.warning("Database integrity error: %s", exc)
    return JSONResponse(
        status_code=409,
        content={"detail": "A record with conflicting unique values or invalid reference already exists."},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled server error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please try again."},
    )


app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(workers.router)
app.include_router(materials.router)
app.include_router(challans.router)
app.include_router(worker_portal.router)
app.include_router(reconciliation.router)
app.include_router(disputes.router)
app.include_router(evidence.router)
app.include_router(reports.router)
app.include_router(search_notifications.router)
app.include_router(intelligence.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "name": "KaryaTrace API",
        "tagline": "Track Every Material. Control Every Process.",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "ok",
    }


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": "karyatrace-backend", "port": settings.PORT}
