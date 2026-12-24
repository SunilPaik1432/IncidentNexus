from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Optional

import aiosmtplib
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.entities import NotificationOutbox, User
from app.services.ws_manager import ws_manager

logger = get_logger(__name__)


def enqueue_notification(
    db: AsyncSession,
    *,
    incident_id: Optional[str],
    recipient: User,
    event_type: str,
    subject: str,
    body: str,
) -> tuple[NotificationOutbox, NotificationOutbox]:
    """Enqueue both in-app and email notifications in the current DB transaction."""
    now = datetime.now(timezone.utc)
    in_app = NotificationOutbox(
        incident_id=incident_id,
        recipient_user_id=recipient.id,
        recipient_email=recipient.email,
        channel="in_app",
        event_type=event_type,
        subject=subject,
        body=body,
        status="pending",
        is_read=False,
        attempts=0,
        next_retry_at=now,
    )
    email_row = NotificationOutbox(
        incident_id=incident_id,
        recipient_user_id=recipient.id,
        recipient_email=recipient.email,
        channel="email",
        event_type=event_type,
        subject=subject,
        body=body,
        status="pending",
        is_read=True,
        attempts=0,
        next_retry_at=now,
    )
    db.add(in_app)
    db.add(email_row)
    return in_app, email_row


async def send_smtp_email(recipient_email: str, subject: str, body: str) -> None:
    """Send an email via configured SMTP server (Mailpit in Docker)."""
    settings = get_settings()
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = recipient_email
    msg["Subject"] = subject
    msg.set_content(body)

    await aiosmtplib.send(
        msg,
        hostname=settings.SMTP_HOST,
        port=settings.SMTP_PORT,
        use_tls=settings.SMTP_USE_TLS,
        timeout=10,
    )


async def reclaim_stale_processing(db: AsyncSession, stale_seconds: int = 120) -> int:
    """Reclaim outbox jobs stuck in 'processing' beyond stale_seconds."""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=stale_seconds)
    res = await db.execute(
        update(NotificationOutbox)
        .where(
            NotificationOutbox.status == "processing",
            NotificationOutbox.claimed_at < cutoff,
        )
        .values(status="pending", claimed_at=None)
        .execution_options(synchronize_session=False)
    )
    if res.rowcount:
        await db.commit()
    return res.rowcount or 0


async def process_outbox_batch(db: AsyncSession, batch_size: int = 25) -> int:
    """Atomically claim and process due pending notifications with exponential backoff and dead-lettering."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    await reclaim_stale_processing(db)

    candidate_ids = (
        await db.execute(
            select(NotificationOutbox.id)
            .where(
                NotificationOutbox.status == "pending",
                NotificationOutbox.next_retry_at <= now,
            )
            .order_by(NotificationOutbox.created_at.asc())
            .limit(batch_size)
        )
    ).scalars().all()

    processed = 0
    for outbox_id in candidate_ids:
        claim_res = await db.execute(
            update(NotificationOutbox)
            .where(
                NotificationOutbox.id == outbox_id,
                NotificationOutbox.status == "pending",
            )
            .values(status="processing", claimed_at=now)
            .execution_options(synchronize_session=False)
        )
        await db.commit()
        if claim_res.rowcount != 1:
            continue

        item = (
            await db.execute(
                select(NotificationOutbox)
                .where(NotificationOutbox.id == outbox_id)
                .execution_options(populate_existing=True)
            )
        ).scalar_one_or_none()
        if not item:
            continue

        try:
            if item.channel == "in_app":
                if item.recipient_user_id:
                    await ws_manager.send_to_user(
                        item.recipient_user_id,
                        {
                            "type": "notification.created",
                            "notification": {
                                "id": item.id,
                                "incident_id": item.incident_id,
                                "event_type": item.event_type,
                                "subject": item.subject,
                                "body": item.body,
                                "is_read": item.is_read,
                                "created_at": item.created_at.isoformat(),
                            },
                        },
                    )
                item.status = "sent"
                item.sent_at = datetime.now(timezone.utc)
                item.claimed_at = None
            elif item.channel == "email":
                await send_smtp_email(item.recipient_email, item.subject, item.body)
                item.status = "sent"
                item.sent_at = datetime.now(timezone.utc)
                item.claimed_at = None
            else:
                item.status = "dead_letter"
                item.claimed_at = None
                item.last_error = f"Unsupported channel: {item.channel}"
            processed += 1
        except Exception as exc:
            item.attempts += 1
            item.claimed_at = None
            item.last_error = str(exc)[:1000]
            if item.attempts >= settings.OUTBOX_MAX_ATTEMPTS:
                item.status = "dead_letter"
                logger.error(
                    "outbox_delivery_dead_lettered",
                    outbox_id=item.id,
                    channel=item.channel,
                    attempts=item.attempts,
                    error=item.last_error,
                )
            else:
                item.status = "pending"
                backoff_seconds = min(300, (2 ** item.attempts) * 5)
                item.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=backoff_seconds)
                logger.warning(
                    "outbox_delivery_retry_scheduled",
                    outbox_id=item.id,
                    channel=item.channel,
                    attempts=item.attempts,
                    next_retry_in_sec=backoff_seconds,
                    error=item.last_error,
                )
        await db.commit()

    return processed
