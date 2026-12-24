import hashlib
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.entities import (
    Client,
    Incident,
    TimelineEvent,
    User,
    WebhookReceipt,
)
from app.schemas.incident import IncidentCreate, IncidentUpdate, WebhookIncidentCreate
from app.services.notification_service import enqueue_notification
from app.services.sla_service import compute_deadlines, ensure_utc
from app.services.ws_manager import ws_manager


class ConflictError(Exception):
    pass


class NotFoundError(Exception):
    pass


class BadRequestError(Exception):
    pass


async def _next_incident_key(db: AsyncSession) -> str:
    count_val = (await db.execute(select(func.count(Incident.id)))).scalar_one() or 0
    candidate = f"INC-{count_val + 1:04d}"
    exists = (await db.execute(select(Incident.id).where(Incident.incident_key == candidate))).scalar_one_or_none()
    if exists is None:
        return candidate
    return f"INC-{count_val + 1:04d}-{uuid.uuid4().hex[:4].upper()}"


async def get_incident_by_id(
    db: AsyncSession,
    incident_id: str,
    with_details: bool = False,
) -> Incident:
    stmt = select(Incident).where(Incident.id == incident_id).execution_options(populate_existing=True)
    if with_details:
        stmt = stmt.options(
            selectinload(Incident.timeline_events),
            selectinload(Incident.attachments),
        )
    inc = (await db.execute(stmt)).scalar_one_or_none()
    if not inc:
        raise NotFoundError("Incident not found")
    return inc


async def create_incident_manual(
    db: AsyncSession,
    payload: IncidentCreate,
    actor: User,
) -> Incident:
    client = (await db.execute(select(Client).where(Client.id == payload.client_id))).scalar_one_or_none()
    if not client:
        raise BadRequestError("Invalid client_id")

    owner: Optional[User] = None
    if payload.owner_id:
        owner = (await db.execute(select(User).where(User.id == payload.owner_id, User.is_active.is_(True)))).scalar_one_or_none()
        if not owner:
            raise BadRequestError("Invalid owner_id")

    now = datetime.now(timezone.utc)
    ack_deadline, resolve_deadline = await compute_deadlines(db, payload.severity, now)
    inc_key = await _next_incident_key(db)

    incident = Incident(
        incident_key=inc_key,
        title=payload.title.strip(),
        description=payload.description.strip(),
        client_id=client.id,
        severity=payload.severity,
        status="open",
        owner_id=owner.id if owner else None,
        created_by_id=actor.id,
        source="manual",
        affected_systems=[s.strip() for s in payload.affected_systems if s.strip()],
        version=1,
        ack_deadline=ack_deadline,
        resolve_deadline=resolve_deadline,
        created_at=now,
        updated_at=now,
    )
    db.add(incident)
    await db.flush()

    db.add(
        TimelineEvent(
            incident_id=incident.id,
            actor_id=actor.id,
            actor_name=actor.full_name,
            event_type="created",
            message=f"Incident {inc_key} created manually ({payload.severity}) for {client.name}.",
            metadata_json={"severity": payload.severity, "source": "manual"},
        )
    )

    if owner:
        db.add(
            TimelineEvent(
                incident_id=incident.id,
                actor_id=actor.id,
                actor_name=actor.full_name,
                event_type="assigned",
                message=f"Assigned to {owner.full_name}.",
                metadata_json={"owner_id": owner.id},
            )
        )
        enqueue_notification(
            db,
            incident_id=incident.id,
            recipient=owner,
            event_type="assignment",
            subject=f"[IncidentNexus] Assigned: {inc_key} ({incident.severity}) - {incident.title}",
            body=(
                f"You have been assigned to incident {inc_key}.\n"
                f"Client: {client.name}\nSeverity: {incident.severity}\n"
                f"Ack Deadline: {ack_deadline.isoformat()}\nResolve Deadline: {resolve_deadline.isoformat()}"
            ),
        )

    await db.commit()
    created = await get_incident_by_id(db, incident.id, with_details=False)
    await ws_manager.broadcast_all(
        {"type": "incident.created", "incident_id": created.id, "incident_key": created.incident_key}
    )
    return created


async def create_incident_from_webhook(
    db: AsyncSession,
    payload: WebhookIncidentCreate,
    idempotency_key: str,
    raw_body: bytes,
    source_ip: Optional[str],
) -> tuple[Incident, bool]:
    """Idempotent webhook incident creation. Returns (incident, is_replay)."""
    existing_receipt = (
        await db.execute(select(WebhookReceipt).where(WebhookReceipt.idempotency_key == idempotency_key))
    ).scalar_one_or_none()
    if existing_receipt:
        existing_inc = await get_incident_by_id(db, existing_receipt.incident_id, with_details=False)
        return existing_inc, True

    client = (await db.execute(select(Client).where(Client.slug == payload.client_slug))).scalar_one_or_none()
    if not client:
        raise BadRequestError(f"Unknown client_slug '{payload.client_slug}'")

    owner: Optional[User] = None
    if payload.owner_email:
        owner = (
            await db.execute(select(User).where(User.email == payload.owner_email, User.is_active.is_(True)))
        ).scalar_one_or_none()
        if not owner:
            raise BadRequestError(f"Unknown active owner_email '{payload.owner_email}'")

    now = datetime.now(timezone.utc)
    ack_deadline, resolve_deadline = await compute_deadlines(db, payload.severity, now)
    inc_key = await _next_incident_key(db)
    payload_hash = hashlib.sha256(raw_body).hexdigest()

    for attempt in range(2):
        if attempt > 0:
            inc_key = f"{inc_key}-{uuid.uuid4().hex[:4].upper()}"
        incident = Incident(
            incident_key=inc_key,
            title=payload.title.strip(),
            description=payload.description.strip(),
            client_id=client.id,
            severity=payload.severity,
            status="open",
            owner_id=owner.id if owner else None,
            created_by_id=None,
            source="webhook",
            affected_systems=[s.strip() for s in payload.affected_systems if s.strip()],
            version=1,
            ack_deadline=ack_deadline,
            resolve_deadline=resolve_deadline,
            created_at=now,
            updated_at=now,
        )
        try:
            db.add(incident)
            await db.flush()

            receipt = WebhookReceipt(
                idempotency_key=idempotency_key,
                incident_id=incident.id,
                source_ip=source_ip,
                payload_hash=payload_hash,
                created_at=now,
            )
            db.add(receipt)

            db.add(
                TimelineEvent(
                    incident_id=incident.id,
                    actor_id=None,
                    actor_name="Webhook Integration",
                    event_type="created",
                    message=f"Incident {inc_key} ingested via authenticated webhook ({payload.severity}) for {client.name}.",
                    metadata_json={"idempotency_key": idempotency_key, "external_id": payload.external_id},
                )
            )

            if owner:
                db.add(
                    TimelineEvent(
                        incident_id=incident.id,
                        actor_id=None,
                        actor_name="Webhook Integration",
                        event_type="assigned",
                        message=f"Auto-assigned to {owner.full_name}.",
                        metadata_json={"owner_id": owner.id},
                    )
                )
                enqueue_notification(
                    db,
                    incident_id=incident.id,
                    recipient=owner,
                    event_type="assignment",
                    subject=f"[IncidentNexus] Assigned: {inc_key} ({incident.severity}) - {incident.title}",
                    body=f"Webhook incident {inc_key} was assigned to you.\nClient: {client.name}\nSeverity: {incident.severity}",
                )

            await db.commit()
            break
        except IntegrityError:
            await db.rollback()
            existing_receipt = (
                await db.execute(select(WebhookReceipt).where(WebhookReceipt.idempotency_key == idempotency_key))
            ).scalar_one_or_none()
            if existing_receipt:
                existing_inc = await get_incident_by_id(db, existing_receipt.incident_id, with_details=False)
                return existing_inc, True
            if attempt == 1:
                raise

    created = await get_incident_by_id(db, incident.id, with_details=False)
    await ws_manager.broadcast_all(
        {"type": "incident.created", "incident_id": created.id, "incident_key": created.incident_key}
    )
    return created, False


async def update_incident(
    db: AsyncSession,
    incident_id: str,
    payload: IncidentUpdate,
    actor: User,
) -> Incident:
    incident = await get_incident_by_id(db, incident_id, with_details=False)
    if payload.version != incident.version:
        raise ConflictError(
            f"Optimistic concurrency conflict: expected version {incident.version}, got {payload.version}"
        )

    now = datetime.now(timezone.utc)
    changes: list[str] = []
    update_values: dict[str, object] = {}
    pending_events: list[TimelineEvent] = []
    pending_owner_notif: Optional[User] = None

    incident_key = incident.incident_key
    new_title = incident.title
    new_severity = incident.severity
    new_status = incident.status
    new_resolve_deadline = incident.resolve_deadline

    if payload.title is not None and payload.title.strip() != incident.title:
        new_title = payload.title.strip()
        update_values["title"] = new_title
        changes.append("title updated")

    if payload.description is not None and payload.description.strip() != incident.description:
        update_values["description"] = payload.description.strip()
        changes.append("description updated")

    if payload.affected_systems is not None:
        cleaned = [s.strip() for s in payload.affected_systems if s.strip()]
        if cleaned != incident.affected_systems:
            update_values["affected_systems"] = cleaned
            changes.append("affected systems updated")

    if payload.resolution_summary is not None and payload.resolution_summary.strip() != (incident.resolution_summary or ""):
        update_values["resolution_summary"] = payload.resolution_summary.strip()
        changes.append("resolution summary updated")

    if payload.severity is not None and payload.severity != incident.severity:
        old_sev = incident.severity
        new_severity = payload.severity
        created_utc = ensure_utc(incident.created_at) or now
        ack_dl, res_dl = await compute_deadlines(db, payload.severity, created_utc)
        new_resolve_deadline = res_dl
        update_values["severity"] = new_severity
        update_values["ack_deadline"] = ack_dl
        update_values["resolve_deadline"] = res_dl
        changes.append(f"severity {old_sev} -> {payload.severity}")

    # Owner assignment / unassignment
    if payload.unassign_owner and incident.owner_id is not None:
        update_values["owner_id"] = None
        pending_events.append(
            TimelineEvent(
                incident_id=incident.id,
                actor_id=actor.id,
                actor_name=actor.full_name,
                event_type="assigned",
                message="Incident unassigned.",
            )
        )
        changes.append("unassigned")
    elif payload.owner_id is not None and payload.owner_id != incident.owner_id:
        new_owner = (
            await db.execute(select(User).where(User.id == payload.owner_id, User.is_active.is_(True)))
        ).scalar_one_or_none()
        if not new_owner:
            raise BadRequestError("Invalid owner_id")
        update_values["owner_id"] = new_owner.id
        pending_events.append(
            TimelineEvent(
                incident_id=incident.id,
                actor_id=actor.id,
                actor_name=actor.full_name,
                event_type="assigned",
                message=f"Assigned to {new_owner.full_name}.",
                metadata_json={"owner_id": new_owner.id},
            )
        )
        pending_owner_notif = new_owner
        changes.append(f"assigned to {new_owner.full_name}")

    # Status transition & SLA timestamps
    if payload.status is not None and payload.status != incident.status:
        old_status = incident.status
        new_status = payload.status
        update_values["status"] = new_status
        if payload.status in ("acknowledged", "investigating", "mitigated", "resolved", "closed"):
            if incident.acknowledged_at is None:
                update_values["acknowledged_at"] = now
        if payload.status in ("resolved", "closed"):
            if incident.resolved_at is None:
                update_values["resolved_at"] = now
        if payload.status == "closed":
            if incident.closed_at is None:
                update_values["closed_at"] = now

        pending_events.append(
            TimelineEvent(
                incident_id=incident.id,
                actor_id=actor.id,
                actor_name=actor.full_name,
                event_type="status_changed",
                message=f"Status changed from {old_status} to {payload.status}.",
                metadata_json={"from": old_status, "to": payload.status},
            )
        )
        changes.append(f"status {old_status} -> {payload.status}")

    if changes:
        new_version = payload.version + 1
        update_values["version"] = new_version
        update_values["updated_at"] = now

        upd_stmt = (
            update(Incident)
            .where(Incident.id == incident.id, Incident.version == payload.version)
            .values(**update_values)
            .execution_options(synchronize_session=False)
        )
        res = await db.execute(upd_stmt)
        if res.rowcount == 0:
            await db.rollback()
            raise ConflictError(
                f"Optimistic concurrency conflict on {incident_key}: stale version {payload.version}"
            )

        for ev in pending_events:
            db.add(ev)
        if pending_owner_notif:
            enqueue_notification(
                db,
                incident_id=incident.id,
                recipient=pending_owner_notif,
                event_type="assignment",
                subject=f"[IncidentNexus] Assigned: {incident.incident_key} ({new_severity}) - {new_title}",
                body=(
                    f"{actor.full_name} assigned you to incident {incident.incident_key}.\n"
                    f"Severity: {new_severity}\nStatus: {new_status}\n"
                    f"Resolve Deadline: {ensure_utc(new_resolve_deadline).isoformat()}"
                ),
            )
        if not any(c.startswith("status ") or c.startswith("assigned") or c == "unassigned" for c in changes):
            db.add(
                TimelineEvent(
                    incident_id=incident.id,
                    actor_id=actor.id,
                    actor_name=actor.full_name,
                    event_type="updated",
                    message=f"Updated incident fields: {', '.join(changes)}.",
                )
            )
        await db.commit()
        db.expunge_all()
        await ws_manager.broadcast_all(
            {"type": "incident.updated", "incident_id": incident.id, "version": new_version}
        )

    return await get_incident_by_id(db, incident.id, with_details=True)


async def add_note(
    db: AsyncSession,
    incident_id: str,
    message: str,
    actor: User,
) -> TimelineEvent:
    incident = await get_incident_by_id(db, incident_id, with_details=False)
    event = TimelineEvent(
        incident_id=incident.id,
        actor_id=actor.id,
        actor_name=actor.full_name,
        event_type="note_added",
        message=message.strip(),
    )
    db.add(event)
    incident.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(event)
    await ws_manager.broadcast_all(
        {"type": "incident.updated", "incident_id": incident.id, "reason": "note_added"}
    )
    return event
