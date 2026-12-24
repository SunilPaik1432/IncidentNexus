import asyncio
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.services.notification_service import process_outbox_batch
from app.services.sla_service import evaluate_sla_states

logger = get_logger(__name__)


async def sla_worker_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    factory = get_session_factory()
    logger.info("sla_worker_started", interval_sec=settings.SLA_CHECK_INTERVAL_SECONDS)
    while not stop_event.is_set():
        try:
            async with factory() as db:
                await evaluate_sla_states(db)
        except Exception as exc:
            logger.error("sla_worker_error", error=str(exc))
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=settings.SLA_CHECK_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            continue


async def outbox_worker_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    factory = get_session_factory()
    logger.info("outbox_worker_started", interval_sec=settings.OUTBOX_POLL_INTERVAL_SECONDS)
    while not stop_event.is_set():
        try:
            async with factory() as db:
                await process_outbox_batch(db)
        except Exception as exc:
            logger.error("outbox_worker_error", error=str(exc))
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=settings.OUTBOX_POLL_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            continue
