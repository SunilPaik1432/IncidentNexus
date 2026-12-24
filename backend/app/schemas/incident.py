from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

SeverityType = Literal["P1", "P2", "P3", "P4"]
StatusType = Literal["open", "acknowledged", "investigating", "mitigated", "resolved", "closed"]


class ClientOut(BaseModel):
    id: str
    name: str
    slug: str
    contact_email: str
    tier: str

    model_config = {"from_attributes": True}


class ClientCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    slug: str = Field(min_length=2, max_length=64, pattern=r"^[a-z0-9-]+$")
    contact_email: str = Field(min_length=5, max_length=255)
    tier: Literal["enterprise", "standard"] = "enterprise"


class OwnerOut(BaseModel):
    id: str
    full_name: str
    email: str
    role: str

    model_config = {"from_attributes": True}


class TimelineEventOut(BaseModel):
    id: str
    incident_id: str
    actor_id: Optional[str] = None
    actor_name: str
    event_type: str
    message: str
    metadata_json: Optional[dict[str, Any]] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AttachmentOut(BaseModel):
    id: str
    incident_id: str
    uploaded_by_id: Optional[str] = None
    uploaded_by_name: str
    original_filename: str
    content_type: str
    size_bytes: int
    sha256_hash: str
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(default="", max_length=10000)
    client_id: str
    severity: SeverityType
    owner_id: Optional[str] = None
    affected_systems: list[str] = Field(default_factory=list, max_length=50)


class WebhookIncidentCreate(BaseModel):
    external_id: Optional[str] = Field(default=None, max_length=128)
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(default="", max_length=10000)
    client_slug: str = Field(min_length=2, max_length=64)
    severity: SeverityType
    owner_email: Optional[str] = None
    affected_systems: list[str] = Field(default_factory=list, max_length=50)


class IncidentUpdate(BaseModel):
    version: int = Field(ge=1)
    title: Optional[str] = Field(default=None, min_length=3, max_length=255)
    description: Optional[str] = Field(default=None, max_length=10000)
    severity: Optional[SeverityType] = None
    status: Optional[StatusType] = None
    owner_id: Optional[str] = None
    unassign_owner: bool = False
    affected_systems: Optional[list[str]] = Field(default=None, max_length=50)
    resolution_summary: Optional[str] = Field(default=None, max_length=10000)


class NoteCreate(BaseModel):
    message: str = Field(min_length=1, max_length=5000)


class IncidentOut(BaseModel):
    id: str
    incident_key: str
    title: str
    description: str
    client_id: str
    client: ClientOut
    severity: SeverityType
    status: StatusType
    owner_id: Optional[str] = None
    owner: Optional[OwnerOut] = None
    source: str
    affected_systems: list[str]
    resolution_summary: Optional[str] = None
    version: int
    ack_deadline: datetime
    resolve_deadline: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    sla_ack_warned: bool
    sla_ack_breached: bool
    sla_resolve_warned: bool
    sla_resolve_breached: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IncidentDetailOut(IncidentOut):
    timeline_events: list[TimelineEventOut] = Field(default_factory=list)
    attachments: list[AttachmentOut] = Field(default_factory=list)


class WebhookResponse(BaseModel):
    status: Literal["created", "idempotent_replay"]
    incident: IncidentOut
