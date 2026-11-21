"""
AgentFlow AI — FastAPI application entrypoint.

Wires together all routers, middleware, lifespan events, and exception handlers.
"""
from __future__ import annotations

import logging
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import init_db, close_db
from app.redis_client import get_redis_client, close_redis

# ── Router imports ────────────────────────────────────────────────────────────
from app.auth.router import router as auth_router
from app.agents.router import router as agents_router
from app.execution.router import router as execution_router
from app.tools.registry import router as tools_router
from app.memory.router import router as memory_router
from app.rag.router import router as rag_router
from app.approval.router import router as approval_router
from app.monitoring.router import router as monitoring_router
from app.analytics.router import router as analytics_router
from app.chat.router import router as chat_router
from app.multi_agent.router import router as multi_agent_router

logger = logging.getLogger(__name__)

# ── Lifespan ──────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle management."""
    # ── Startup ──────────────────────────────────────────────────────────────
    logger.info("Starting AgentFlow AI backend …")

    try:
        await init_db()
        logger.info("Database initialized successfully.")
    except Exception as exc:
        logger.error("Database initialization failed: %s", exc)
        raise

    try:
        redis = await get_redis_client()
        await redis.ping()
        logger.info("Redis connection verified.")
    except Exception as exc:
        logger.warning("Redis ping failed (non-fatal): %s", exc)

    import os
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    yield

    # ── Shutdown ─────────────────────────────────────────────────────────────
    logger.info("Shutting down AgentFlow AI backend …")
    await close_redis()
    await close_db()
    logger.info("Shutdown complete.")


# ── Application factory ───────────────────────────────────────────────────────

def create_application() -> FastAPI:
    app = FastAPI(
        title=settings.PROJECT_NAME,
        description=settings.PROJECT_DESCRIPTION,
        version=settings.PROJECT_VERSION,
        docs_url=f"{settings.API_V1_STR}/docs",
        redoc_url=f"{settings.API_V1_STR}/redoc",
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.get_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ───────────────────────────────────────────────────────────────
    prefix = settings.API_V1_STR
    app.include_router(auth_router,       prefix=f"{prefix}/auth",       tags=["Authentication"])
    app.include_router(agents_router,     prefix=f"{prefix}/agents",     tags=["Agents"])
    app.include_router(execution_router,  prefix=f"{prefix}/executions", tags=["Execution"])
    app.include_router(tools_router,      prefix=f"{prefix}/tools",      tags=["Tools"])
    app.include_router(memory_router,     prefix=f"{prefix}/memory",     tags=["Memory"])
    app.include_router(rag_router,        prefix=f"{prefix}/rag",        tags=["RAG"])
    app.include_router(approval_router,   prefix=f"{prefix}/approvals",  tags=["Approvals"])
    app.include_router(monitoring_router, prefix=f"{prefix}/monitoring", tags=["Monitoring"])
    app.include_router(analytics_router,  prefix=f"{prefix}/analytics",  tags=["Analytics"])
    app.include_router(chat_router,       prefix=f"{prefix}/chat",       tags=["Interactive Chat"])
    app.include_router(multi_agent_router, prefix=f"{prefix}/multi-agent", tags=["Multi-Agent Orchestration"])

    # ── Health check ──────────────────────────────────────────────────────────
    @app.get("/health", tags=["Health"], summary="Health check")
    async def health_check():
        redis_ok = False
        try:
            redis = await get_redis_client()
            await redis.ping()
            redis_ok = True
        except Exception:
            pass
        return {
            "status": "healthy",
            "version": settings.PROJECT_VERSION,
            "environment": settings.APP_ENV,
            "services": {
                "redis": "up" if redis_ok else "down",
            },
        }

    @app.get("/", include_in_schema=False)
    async def root():
        return {"message": f"Welcome to {settings.PROJECT_NAME}", "docs": f"{prefix}/docs"}

    # ── Exception handlers ────────────────────────────────────────────────────
    @app.exception_handler(ValueError)
    async def value_error_handler(request: Request, exc: ValueError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": str(exc)},
        )

    @app.exception_handler(PermissionError)
    async def permission_error_handler(request: Request, exc: PermissionError):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": str(exc)},
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        logger.error("Unhandled exception: %s\n%s", exc, traceback.format_exc())
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error. Please try again later."},
        )

    return app


app = create_application()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG,
        log_level="debug" if settings.DEBUG else "info",
    )
