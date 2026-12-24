from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.entities import Incident, SLAPolicy, TimelineEvent, User
from app.services.notification_service import enqueue_notification
from app.services.ws_manager import ws_manager

logger = get_logger(__name__)

DEFAULT_SLA_CONFIG: dict[str, tuple[int, int, int]] = {
    "P1": (15, 240, 75),
    "P2": (30, 480, 75),
    "P3": (120, 1440, 75),
    "P4": (240, 4320, 75),
}


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def get_sla_policy(db: AsyncSession, severity: str) -> tuple[int, int, int]:
    """Return (ack_minutes, resolve_minutes, warning_threshold_pct) for severity."""
    stmt = select(SLAPolicy).where(SLAPolicy.severity == severity)
    policy = (await db.execute(stmt)).scalar_one_or_none()
    if policy:
        return policy.ack_minutes, policy.resolve_minutes, policy.warning_threshold_pct
    return DEFAULT_SLA_CONFIG.get(severity, (120, 1440, 75))


async def compute_deadlines(
    db: AsyncSession,
    severity: str,
    created_at: datetime,
) -> tuple[datetime, datetime]:
    ack_min, resolve_min, _ = await get_sla_policy(db, severity)
    base = ensure_utc(created_at) or datetime.now(timezone.utc)
    return base + timedelta(minutes=ack_min), base + timedelta(minutes=resolve_min)


def _is_near_breach(created_at: datetime, deadline: datetime, now: datetime, threshold_pct: int) -> bool:
    created_utc = ensure_utc(created_at)
    deadline_utc = ensure_utc(deadline)
    if not created_utc or not deadline_utc:
        return False
    total = (deadline_utc - created_utc).total_seconds()
    if total <= 0:
        return True
    elapsed = (now - created_utc).total_seconds()
    return elapsed >= (total * (threshold_pct / 100.0)) and now < deadline_utc


async def evaluate_sla_states(db: AsyncSession) -> int:
    """Evaluate all non-closed/non-resolved incidents for persistent SLA warnings and breaches."""
    now = datetime.now(timezone.utc)
    stmt = select(Incident).where(Incident.status.notin_(["resolved", "closed"]))
    incidents = (await db.execute(stmt)).scalars().all()

    policies_rows = (await db.execute(select(SLAPolicy))).scalars().all()
    policies = {p.severity: p.warning_threshold_pct for p in policies_rows}

    admin_stmt = select(User).where(User.role == "admin", User.is_active.is_(True))
    fallback_admins = (await db.execute(admin_stmt)).scalars().all()

    changed_ids: list[str] = []

    for inc in incidents:
        threshold_pct = policies.get(inc.severity, DEFAULT_SLA_CONFIG.get(inc.severity, (120, 1440, 75))[2])
        ack_deadline = ensure_utc(inc.ack_deadline)
        resolve_deadline = ensure_utc(inc.resolve_deadline)
        created_at = ensure_utc(inc.created_at)
        recipients = [inc.owner] if inc.owner else list(fallback_admins[:1])
        changed = False

        # Acknowledgement SLA checks (only if not yet acknowledged)
        if inc.acknowledged_at is None and ack_deadline and created_at:
            if now >= ack_deadline and not inc.sla_ack_breached:
                inc.sla_ack_breached = True
                inc.sla_ack_warned = True
                changed = True
                db.add(
                    TimelineEvent(
                        incident_id=inc.id,
                        actor_id=None,
                        actor_name="System / SLA Monitor",
                        event_type="sla_breach",
                        message=f"Acknowledgement SLA breached (deadline {ack_deadline.isoformat()}).",
                    )
                )
                for user in recipients:
                    enqueue_notification(
                        db,
                        incident_id=inc.id,
                        recipient=user,
                        event_type="sla_breach",
                        subject=f"[SLA BREACH] {inc.incident_key} Ack SLA breached ({inc.severity})",
                        body=f"Incident {inc.incident_key} ({inc.title}) breached its acknowledgement SLA at {ack_deadline.isoformat()}.",
                    )
            elif not inc.sla_ack_warned and _is_near_breach(created_at, ack_deadline, now, threshold_pct):
                inc.sla_ack_warned = True
                changed = True
                db.add(
                    TimelineEvent(
                        incident_id=inc.id,
                        actor_id=None,
                        actor_name="System / SLA Monitor",
                        event_type="sla_warning",
                        message=f"Acknowledgement SLA near-breach warning (deadline {ack_deadline.isoformat()}).",
                    )
                )
                for user in recipients:
                    enqueue_notification(
                        db,
                        incident_id=inc.id,
                        recipient=user,
                        event_type="sla_near_breach",
                        subject=f"[SLA WARNING] {inc.incident_key} Ack SLA near breach ({inc.severity})",
                        body=f"Incident {inc.incident_key} ({inc.title}) is approaching its acknowledgement SLA deadline at {ack_deadline.isoformat()}.",
                    )

        # Resolution SLA checks (only if not yet resolved)
        if inc.resolved_at is None and resolve_deadline and created_at:
            if now >= resolve_deadline and not inc.sla_resolve_breached:
                inc.sla_resolve_breached = True
                inc.sla_resolve_warned = True
                changed = True
                db.add(
                    TimelineEvent(
                        incident_id=inc.id,
                        actor_id=None,
                        actor_name="System / SLA Monitor",
                        event_type="sla_breach",
                        message=f"Resolution SLA breached (deadline {resolve_deadline.isoformat()}).",
                    )
                )
                for user in recipients:
                    enqueue_notification(
                        db,
                        incident_id=inc.id,
                        recipient=user,
                        event_type="sla_breach",
                        subject=f"[SLA BREACH] {inc.incident_key} Resolution SLA breached ({inc.severity})",
                        body=f"Incident {inc.incident_key} ({inc.title}) breached its resolution SLA at {resolve_deadline.isoformat()}.",
                    )
            elif not inc.sla_resolve_warned and _is_near_breach(created_at, resolve_deadline, now, threshold_pct):
                inc.sla_resolve_warned = True
                changed = True
                db.add(
                    TimelineEvent(
                        incident_id=inc.id,
                        actor_id=None,
                        actor_name="System / SLA Monitor",
                        event_type="sla_warning",
                        message=f"Resolution SLA near-breach warning (deadline {resolve_deadline.isoformat()}).",
                    )
                )
                for user in recipients:
                    enqueue_notification(
                        db,
                        incident_id=inc.id,
                        recipient=user,
                        event_type="sla_near_breach",
                        subject=f"[SLA WARNING] {inc.incident_key} Resolution SLA near breach ({inc.severity})",
                        body=f"Incident {inc.incident_key} ({inc.title}) is approaching its resolution SLA deadline at {resolve_deadline.isoformat()}.",
                    )

        if changed:
            inc.updated_at = now
            changed_ids.append(inc.id)

    if changed_ids:
        await db.commit()
        for inc_id in changed_ids:
            await ws_manager.broadcast_all(
                {"type": "incident.updated", "incident_id": inc_id, "reason": "sla_update"}
            )
        logger.info("sla_monitor_updated_incidents", count=len(changed_ids))

    return len(changed_ids)
