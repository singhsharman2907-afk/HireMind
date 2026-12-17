from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.database import init_db
from app.core.logging import logger
from app.routers import auth, candidates, dashboard, jobs, matches, rag, resumes


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    init_db()
    logger.info("HireMind API initialized (env=%s)", settings.APP_ENV)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="HireMind API",
        description="AI-Powered Recruitment & Resume Intelligence Platform",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.get("/api/health", tags=["Health"])
    def health_check():
        return {"status": "healthy", "service": settings.APP_NAME}

    app.include_router(auth.router)
    app.include_router(jobs.router)
    app.include_router(resumes.router)
    app.include_router(candidates.router)
    app.include_router(matches.router)
    app.include_router(rag.router)
    app.include_router(dashboard.router)

    return app


app = create_app()
