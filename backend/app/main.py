import asyncio
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import structlog

from app.api import auth, clients, health, incidents, metrics, notifications, webhooks, ws
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.logging import configure_logging, get_logger
from app.seed import seed_demo_data
from app.workers.runner import outbox_worker_loop, sla_worker_loop

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.AUTO_SEED_DEMO:
        try:
            factory = get_session_factory()
            async with factory() as db:
                await seed_demo_data(db)
        except Exception as exc:
            logger.warning("auto_seed_skipped_or_failed", error=str(exc))

    stop_event = asyncio.Event()
    tasks: list[asyncio.Task] = []
    if settings.ENABLE_WORKERS:
        tasks.append(asyncio.create_task(sla_worker_loop(stop_event)))
        tasks.append(asyncio.create_task(outbox_worker_loop(stop_event)))

    logger.info("app_started", app=settings.APP_NAME, version=settings.APP_VERSION)
    try:
        yield
    finally:
        stop_event.set()
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        logger.info("app_stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def request_logging_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        if not request.url.path.startswith("/health"):
            logger.info(
                "http_request",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=elapsed_ms,
            )
        return response

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(clients.router)
    app.include_router(incidents.router)
    app.include_router(webhooks.router)
    app.include_router(notifications.router)
    app.include_router(metrics.router)
    app.include_router(ws.router)
    return app


app = create_app()
