"""FastAPI application entrypoint for the ScholarLoop backend facade."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from scholarloop.api.routes import (
    library_router,
    monitoring_router,
    papers_router,
    research_router,
)


def create_app() -> FastAPI:
    """Create and configure the ScholarLoop FastAPI application."""
    application = FastAPI(
        title="ScholarLoop API",
        description="API for the ScholarLoop AI Research Agent",
        version="0.1.0",
    )

    @application.get("/", tags=["health"])
    def root() -> dict[str, str]:
        return {
            "message": "Welcome to ScholarLoop API",
            "status": "running",
        }

    @application.get("/health", tags=["health"])
    def health_check() -> dict[str, str]:
        return {
            "status": "healthy",
            "service": "ScholarLoop API",
        }

    @application.exception_handler(Exception)
    def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error."},
        )

    application.include_router(research_router)
    application.include_router(papers_router)
    application.include_router(library_router)
    application.include_router(monitoring_router)
    return application


app = create_app()
