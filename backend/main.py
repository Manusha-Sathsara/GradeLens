"""
GradeLens v2.0 — FastAPI Application Entry Point
Central Academic Result Registry, GPA Ledger & Cohort Ranking Hub
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi import Limiter
from slowapi.util import get_remote_address

from core.config import get_settings
from core.security import SecurityHeadersMiddleware
from database.connection import create_all_tables, test_connection

settings = get_settings()
limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])


@asynccontextmanager
async def lifespan(_: FastAPI):
    test_connection()
    create_all_tables()
    yield


app = FastAPI(
    title="GradeLens API",
    description="SUSL Faculty of Computing academic result registry, GPA ledger, OCR workbench, and handbook advisor.",
    version="2.0.0",
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With", "X-Dev-Role", "X-Dev-Index"],
)


@app.get("/")
async def root():
    return {
        "service": "GradeLens API",
        "version": "2.0.0",
        "status": "healthy",
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "environment": settings.ENV,
        "dev_auth_mode": settings.is_dev_auth_enabled,
        "ocr_primary_provider": settings.OCR_PRIMARY_PROVIDER,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
    }


# Import and mount v1 routers
from api import v1_auth, v1_registry, v1_ocr, v1_advisor, v1_compat

app.include_router(v1_auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(v1_registry.router, prefix="/api/v1", tags=["Registry & Analytics"])
app.include_router(v1_compat.router, prefix="/api/v1", tags=["Frontend API v1"])
app.include_router(v1_ocr.router, prefix="/api/v1/ocr", tags=["OCR & Verification"])
app.include_router(v1_advisor.router, prefix="/api/v1/advisor", tags=["Handbook Advisor"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
