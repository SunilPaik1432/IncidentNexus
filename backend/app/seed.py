import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.core.security import hash_password
from app.models.entities import Client, Incident, SLAPolicy, TimelineEvent, User

logger = get_logger(__name__)

DEMO_USERS = [
    ("admin@incidentnexus.dev", "Alex Mercer (Admin)", "Admin123!", "admin"),
    ("lead@incidentnexus.dev", "Priya Nair (SOC Lead)", "Analyst123!", "analyst"),
    ("analyst@incidentnexus.dev", "Marcus Vance (Analyst)", "Analyst123!", "analyst"),
    ("viewer@incidentnexus.dev", "Elena Rostova (Viewer)", "Viewer123!", "viewer"),
]

DEMO_CLIENTS = [
    ("FinCore Banking", "fincore", "secops@fincore.example", "enterprise"),
    ("CloudPulse SaaS", "cloudpulse", "alerts@cloudpulse.example", "enterprise"),
    ("MediGrid Health", "medigrid", "noc@medigrid.example", "standard"),
]

DEMO_POLICIES = [
    ("P1", 15, 240, 75),
    ("P2", 30, 480, 75),
    ("P3", 120, 1440, 75),
    ("P4", 240, 4320, 75),
]


async def seed_demo_data(db: AsyncSession) -> None:
    """Idempotently seed demo users, clients, SLA policies, and sample incidents."""
    users_by_email: dict[str, User] = {}
    for email, name, password, role in DEMO_USERS:
        existing = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if not existing:
            existing = User(
                email=email,
                full_name=name,
                password_hash=hash_password(password),
                role=role,
                is_active=True,
            )
            db.add(existing)
            await db.flush()
        users_by_email[email] = existing

    clients_by_slug: dict[str, Client] = {}
    for name, slug, contact_email, tier in DEMO_CLIENTS:
        existing = (await db.execute(select(Client).where(Client.slug == slug))).scalar_one_or_none()
        if not existing:
            existing = Client(name=name, slug=slug, contact_email=contact_email, tier=tier)
            db.add(existing)
            await db.flush()
        clients_by_slug[slug] = existing

    for severity, ack_m, res_m, warn_pct in DEMO_POLICIES:
        existing = (await db.execute(select(SLAPolicy).where(SLAPolicy.severity == severity))).scalar_one_or_none()
        if not existing:
            db.add(
                SLAPolicy(
                    severity=severity,
                    ack_minutes=ack_m,
                    resolve_minutes=res_m,
                    warning_threshold_pct=warn_pct,
                )
            )

    await db.flush()

    # Only seed sample incidents if database has none yet
    existing_inc = (await db.execute(select(Incident.id).limit(1))).scalar_one_or_none()
    if existing_inc is None:
        now = datetime.now(timezone.utc)
        analyst = users_by_email["analyst@incidentnexus.dev"]
        lead = users_by_email["lead@incidentnexus.dev"]
        fincore = clients_by_slug["fincore"]
        cloudpulse = clients_by_slug["cloudpulse"]
        medigrid = clients_by_slug["medigrid"]

        samples = [
            {
                "key": "INC-0001",
                "title": "Suspicious Kerberoasting burst on FinCore AD",
                "desc": "SIEM correlation rule detected 48 TGS requests in 90 seconds from jump host.",
                "client": fincore,
                "severity": "P1",
                "status": "investigating",
                "owner": lead,
                "systems": ["ad-dc-01.fincore.local", "jump-02.fincore.local"],
                "created_at": now - timedelta(minutes=25),
                "ack_at": now - timedelta(minutes=19),
                "res_at": None,
                "ack_dl": now - timedelta(minutes=10),
                "res_dl": now + timedelta(minutes=215),
                "summary": None,
            },
            {
                "key": "INC-0002",
                "title": "WAF SQLi probe spike against CloudPulse API gateway",
                "desc": "Automated scanner attempting union-based SQLi payloads on /v2/billing.",
                "client": cloudpulse,
                "severity": "P2",
                "status": "open",
                "owner": analyst,
                "systems": ["waf-edge-us-east", "api-gw-01"],
                "created_at": now - timedelta(minutes=24),
                "ack_at": None,
                "res_at": None,
                "ack_dl": now + timedelta(minutes=6),
                "res_dl": now + timedelta(minutes=456),
                "summary": None,
            },
            {
                "key": "INC-0003",
                "title": "Phishing campaign targeting MediGrid finance",
                "desc": "3 employees received credential harvesting links; M365 defender quarantined batch.",
                "client": medigrid,
                "severity": "P3",
                "status": "resolved",
                "owner": analyst,
                "systems": ["m365-exchange", "okta-sso"],
                "created_at": now - timedelta(hours=5),
                "ack_at": now - timedelta(hours=4, minutes=42),
                "res_at": now - timedelta(hours=2, minutes=15),
                "ack_dl": now - timedelta(hours=3),
                "res_dl": now + timedelta(hours=19),
                "summary": "Purged phishing emails, reset 1 user session, blocked sender domain at SEG.",
            },
            {
                "key": "INC-0004",
                "title": "TLS certificate expiry warning on FinCore staging portal",
                "desc": "Automated monitor flagged staging portal cert expiring in 48 hours.",
                "client": fincore,
                "severity": "P4",
                "status": "resolved",
                "owner": lead,
                "systems": ["portal-stg.fincore.local"],
                "created_at": now - timedelta(hours=12),
                "ack_at": now - timedelta(hours=11, minutes=30),
                "res_at": now - timedelta(hours=9),
                "ack_dl": now - timedelta(hours=8),
                "res_dl": now + timedelta(hours=60),
                "summary": "Renewed ACME certificate and verified chain.",
            },
        ]

        for s in samples:
            inc = Incident(
                incident_key=s["key"],
                title=s["title"],
                description=s["desc"],
                client_id=s["client"].id,
                severity=s["severity"],
                status=s["status"],
                owner_id=s["owner"].id,
                created_by_id=lead.id,
                source="manual",
                affected_systems=s["systems"],
                resolution_summary=s["summary"],
                version=1,
                ack_deadline=s["ack_dl"],
                resolve_deadline=s["res_dl"],
                acknowledged_at=s["ack_at"],
                resolved_at=s["res_at"],
                created_at=s["created_at"],
                updated_at=s["created_at"],
            )
            db.add(inc)
            await db.flush()
            db.add(
                TimelineEvent(
                    incident_id=inc.id,
                    actor_id=lead.id,
                    actor_name=lead.full_name,
                    event_type="created",
                    message=f"Seeded incident {s['key']} ({s['severity']}) for {s['client'].name}.",
                    created_at=s["created_at"],
                )
            )
            if s["ack_at"]:
                db.add(
                    TimelineEvent(
                        incident_id=inc.id,
                        actor_id=s["owner"].id,
                        actor_name=s["owner"].full_name,
                        event_type="status_changed",
                        message="Incident acknowledged and triage started.",
                        created_at=s["ack_at"],
                    )
                )
            if s["res_at"]:
                db.add(
                    TimelineEvent(
                        incident_id=inc.id,
                        actor_id=s["owner"].id,
                        actor_name=s["owner"].full_name,
                        event_type="status_changed",
                        message=f"Incident resolved: {s['summary']}",
                        created_at=s["res_at"],
                    )
                )

    await db.commit()
    logger.info("demo_seed_completed")


async def run_seed_cli() -> None:
    factory = get_session_factory()
    async with factory() as db:
        await seed_demo_data(db)


if __name__ == "__main__":
    asyncio.run(run_seed_cli())
