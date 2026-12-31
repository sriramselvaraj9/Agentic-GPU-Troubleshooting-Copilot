"""FastAPI application factory and runtime middleware."""

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.database import dispose_engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, request_id_var
from app.core.qdrant_client import close_qdrant_client
from app.core.redis_client import close_redis_client
from app.services.health_service import HealthService

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    health_service: HealthService | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "Starting backend service",
            extra={
                "service": cfg.app_name,
                "version": cfg.app_version,
                "environment": cfg.app_env,
                "llm_provider": cfg.llm_provider,
                "gpu_provider": cfg.gpu_provider,
            },
        )
        yield
        await close_qdrant_client()
        await close_redis_client()
        await dispose_engine()
        logger.info("Stopped backend service and closed dependency clients")

    app = FastAPI(
        title=cfg.app_name,
        version=cfg.app_version,
        description="Agentic GPU Workload Reliability & Optimization Copilot API",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.health_service = health_service or HealthService(cfg)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming_id = request.headers.get("X-Request-ID")
        stripped_id = incoming_id.strip() if incoming_id else ""
        request_id = stripped_id or str(uuid.uuid4())
        token = request_id_var.set(request_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            request_id_var.reset(token)

        response.headers["X-Request-ID"] = request_id
        logger.info(
            "HTTP request completed",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "request_id": request_id,
            },
        )
        return response

    register_exception_handlers(app, debug=cfg.debug)

    app.include_router(health_router)
    app.include_router(api_v1_router, prefix=cfg.api_v1_prefix)

    return app


app = create_app()
