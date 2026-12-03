from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.exceptions import (
    AppException,
    app_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)
from app.core.logging import setup_logging
from app.database.session import check_database_connection
from app.shared.serializers import StandardResponse

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # Startup: configure logging and verify database reachability.
    setup_logging(debug=settings.debug)
    yield
    # Shutdown: clean up resources if needed.


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Campus Placement & Recruitment Operations SaaS Platform",
    lifespan=lifespan,
)

# CORS middleware for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception handlers
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

# Mount domain routers
from app.modules.auth.router import router as auth_router
from app.modules.institutions.router import router as institutions_router
from app.modules.students.router import router as students_router
from app.modules.companies.router import router as companies_router
from app.modules.drives.router import router as drives_router
from app.modules.eligibility.router import router as eligibility_router
from app.modules.policies.router import router as policies_router
from app.modules.applications.router import router as applications_router
from app.modules.rounds.router import router as rounds_router
from app.modules.interviews.router import router as interviews_router
from app.modules.offers.router import router as offers_router
from app.modules.notifications.router import router as notifications_router
from app.modules.audit.router import router as audit_router
from app.modules.analytics.router import router as analytics_router

app.include_router(auth_router, prefix=settings.api_v1_prefix)
app.include_router(institutions_router, prefix=settings.api_v1_prefix)
app.include_router(students_router, prefix=settings.api_v1_prefix)
app.include_router(companies_router, prefix=settings.api_v1_prefix)
app.include_router(drives_router, prefix=settings.api_v1_prefix)
app.include_router(eligibility_router, prefix=settings.api_v1_prefix)
app.include_router(policies_router, prefix=settings.api_v1_prefix)
app.include_router(applications_router, prefix=settings.api_v1_prefix)
app.include_router(rounds_router, prefix=settings.api_v1_prefix)
app.include_router(interviews_router, prefix=settings.api_v1_prefix)
app.include_router(offers_router, prefix=settings.api_v1_prefix)
app.include_router(notifications_router, prefix=settings.api_v1_prefix)
app.include_router(audit_router, prefix=settings.api_v1_prefix)
app.include_router(analytics_router, prefix=settings.api_v1_prefix)


@app.get(
    f"{settings.api_v1_prefix}/health",
    response_model=StandardResponse[dict],
    status_code=status.HTTP_200_OK,
    tags=["System"],
)
async def health_check() -> JSONResponse:
    db_connected = await check_database_connection()
    health_data = {
        "status": "healthy" if db_connected else "degraded",
        "app": settings.app_name,
        "version": settings.app_version,
        "database": "connected" if db_connected else "disconnected",
    }
    return JSONResponse(
        status_code=status.HTTP_200_OK if db_connected else status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "success": db_connected,
            "data": health_data,
        },
    )


@app.get("/", tags=["System"])
async def root() -> dict:
    return {
        "app": settings.app_name,
        "version": settings.app_version,
        "docs_url": "/docs",
        "health_url": f"{settings.api_v1_prefix}/health",
    }