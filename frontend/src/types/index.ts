export type Role = "admin" | "analyst" | "viewer";
export type Severity = "P1" | "P2" | "P3" | "P4";
export type IncidentStatus =
  | "open"
  | "acknowledged"
  | "investigating"
  | "mitigated"
  | "resolved"
  | "closed";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface Client {
  id: string;
  name: string;
  slug: string;
  contact_email: string;
  tier: string;
}

export interface TimelineEvent {
  id: string;
  incident_id: string;
  actor_id?: string | null;
  actor_name: string;
  event_type: string;
  message: string;
  metadata_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface Attachment {
  id: string;
  incident_id: string;
  uploaded_by_id?: string | null;
  uploaded_by_name: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  sha256_hash: string;
  created_at: string;
}

export interface Incident {
  id: string;
  incident_key: string;
  title: string;
  description: string;
  client_id: string;
  client: Client;
  severity: Severity;
  status: IncidentStatus;
  owner_id?: string | null;
  owner?: { id: string; full_name: string; email: string; role: string } | null;
  source: string;
  affected_systems: string[];
  resolution_summary?: string | null;
  version: number;
  ack_deadline: string;
  resolve_deadline: string;
  acknowledged_at?: string | null;
  resolved_at?: string | null;
  closed_at?: string | null;
  sla_ack_warned: boolean;
  sla_ack_breached: boolean;
  sla_resolve_warned: boolean;
  sla_resolve_breached: boolean;
  created_at: string;
  updated_at: string;
}

export interface IncidentDetail extends Incident {
  timeline_events: TimelineEvent[];
  attachments: Attachment[];
}

export interface ViewerPresence {
  user_id: string;
  full_name: string;
  email: string;
  role: string;
}

export interface NotificationItem {
  id: string;
  incident_id?: string | null;
  recipient_user_id?: string | null;
  recipient_email: string;
  channel: string;
  event_type: string;
  subject: string;
  body: string;
  status: string;
  is_read: boolean;
  created_at: string;
}

export interface SeverityMetric {
  severity: Severity;
  total: number;
  open_count: number;
  mtta_minutes: number | null;
  mttr_minutes: number | null;
}

export interface MetricsResponse {
  total_incidents: number;
  open_incidents: number;
  resolved_incidents: number;
  mtta_minutes: number | null;
  mttr_minutes: number | null;
  sla_ack_compliance_pct: number | null;
  sla_resolve_compliance_pct: number | null;
  by_severity: SeverityMetric[];
}
