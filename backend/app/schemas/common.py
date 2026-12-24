from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: str
    incident_id: Optional[str] = None
    recipient_user_id: Optional[str] = None
    recipient_email: str
    channel: str
    event_type: str
    subject: str
    body: str
    status: str
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SeverityMetric(BaseModel):
    severity: str
    total: int
    open_count: int
    mtta_minutes: Optional[float] = None
    mttr_minutes: Optional[float] = None


class MetricsOut(BaseModel):
    total_incidents: int
    open_incidents: int
    resolved_incidents: int
    mtta_minutes: Optional[float] = None
    mttr_minutes: Optional[float] = None
    sla_ack_compliance_pct: Optional[float] = None
    sla_resolve_compliance_pct: Optional[float] = None
    by_severity: list[SeverityMetric]
