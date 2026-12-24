import time
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.models.entities import NotificationOutbox
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["health"])
_START_TIME = time.monotonic()


@router.get("/health")
async def health_live():
    settings = get_settings()
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


@router.get("/health/ready")
async def health_ready(db: AsyncSession = Depends(get_db)):
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database unavailable: {exc}",
        )


@router.get("/health/metrics")
async def operational_metrics(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(NotificationOutbox.status, func.count(NotificationOutbox.id)).group_by(
                NotificationOutbox.status
            )
        )
    ).all()
    outbox_counts = {status_name: count for status_name, count in rows}
    return {
        "uptime_seconds": round(time.monotonic() - _START_TIME, 2),
        "ws_active_connections": ws_manager.active_connections,
        "ws_event_seq": ws_manager.current_seq,
        "outbox": {
            "pending": outbox_counts.get("pending", 0),
            "processing": outbox_counts.get("processing", 0),
            "sent": outbox_counts.get("sent", 0),
            "dead_letter": outbox_counts.get("dead_letter", 0),
        },
    }
