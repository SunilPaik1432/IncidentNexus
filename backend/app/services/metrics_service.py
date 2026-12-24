from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Incident
from app.schemas.common import MetricsOut, SeverityMetric
from app.services.sla_service import ensure_utc


async def compute_metrics(
    db: AsyncSession,
    client_id: Optional[str] = None,
) -> MetricsOut:
    stmt = select(Incident)
    if client_id:
        stmt = stmt.where(Incident.client_id == client_id)

    incidents = (await db.execute(stmt)).scalars().all()
    total = len(incidents)
    open_count = sum(1 for i in incidents if i.status not in ("resolved", "closed"))
    resolved_count = sum(1 for i in incidents if i.status in ("resolved", "closed"))

    ack_durations: list[float] = []
    resolve_durations: list[float] = []
    ack_evaluated = 0
    ack_compliant = 0
    resolve_evaluated = 0
    resolve_compliant = 0

    by_sev_data: dict[str, list[Incident]] = {"P1": [], "P2": [], "P3": [], "P4": []}

    for inc in incidents:
        by_sev_data.setdefault(inc.severity, []).append(inc)
        created = ensure_utc(inc.created_at)
        acked = ensure_utc(inc.acknowledged_at)
        resolved = ensure_utc(inc.resolved_at)
        ack_dl = ensure_utc(inc.ack_deadline)
        res_dl = ensure_utc(inc.resolve_deadline)

        if created and acked:
            ack_durations.append(max(0.0, (acked - created).total_seconds() / 60.0))
            ack_evaluated += 1
            if not inc.sla_ack_breached and (ack_dl is None or acked <= ack_dl):
                ack_compliant += 1
        elif inc.sla_ack_breached:
            ack_evaluated += 1

        if created and resolved:
            resolve_durations.append(max(0.0, (resolved - created).total_seconds() / 60.0))
            resolve_evaluated += 1
            if not inc.sla_resolve_breached and (res_dl is None or resolved <= res_dl):
                resolve_compliant += 1
        elif inc.sla_resolve_breached:
            resolve_evaluated += 1

    mtta = round(sum(ack_durations) / len(ack_durations), 2) if ack_durations else None
    mttr = round(sum(resolve_durations) / len(resolve_durations), 2) if resolve_durations else None
    ack_pct = round((ack_compliant / ack_evaluated) * 100.0, 1) if ack_evaluated else None
    res_pct = round((resolve_compliant / resolve_evaluated) * 100.0, 1) if resolve_evaluated else None

    sev_metrics: list[SeverityMetric] = []
    for sev in ("P1", "P2", "P3", "P4"):
        items = by_sev_data.get(sev, [])
        sev_ack = [
            max(0.0, (ensure_utc(i.acknowledged_at) - ensure_utc(i.created_at)).total_seconds() / 60.0)
            for i in items
            if i.acknowledged_at and i.created_at
        ]
        sev_res = [
            max(0.0, (ensure_utc(i.resolved_at) - ensure_utc(i.created_at)).total_seconds() / 60.0)
            for i in items
            if i.resolved_at and i.created_at
        ]
        sev_metrics.append(
            SeverityMetric(
                severity=sev,
                total=len(items),
                open_count=sum(1 for i in items if i.status not in ("resolved", "closed")),
                mtta_minutes=round(sum(sev_ack) / len(sev_ack), 2) if sev_ack else None,
                mttr_minutes=round(sum(sev_res) / len(sev_res), 2) if sev_res else None,
            )
        )

    return MetricsOut(
        total_incidents=total,
        open_incidents=open_count,
        resolved_incidents=resolved_count,
        mtta_minutes=mtta,
        mttr_minutes=mttr,
        sla_ack_compliance_pct=ack_pct,
        sla_resolve_compliance_pct=res_pct,
        by_severity=sev_metrics,
    )
