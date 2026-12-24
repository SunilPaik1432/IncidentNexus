import type {
  Attachment,
  Client,
  Incident,
  IncidentDetail,
  MetricsResponse,
  NotificationItem,
  Severity,
  IncidentStatus,
  TimelineEvent,
  User,
} from "../types";

const TOKEN_KEY = "incidentnexus_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(path, { ...options, headers });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail)) {
        message = data.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join("; ");
      }
    } catch {
      // ignore json parse error
    }
    throw new ApiError(res.status, message);
  }
  return (await res.json()) as T;
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string; user: User }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  me: () => request<User>("/api/v1/auth/me"),
  listUsers: () => request<User[]>("/api/v1/users"),
  listClients: () => request<Client[]>("/api/v1/clients"),

  listIncidents: (params: {
    client_id?: string;
    severity?: string;
    status?: string;
    q?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params.client_id) qs.set("client_id", params.client_id);
    if (params.severity) qs.set("severity", params.severity);
    if (params.status) qs.set("status", params.status);
    if (params.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<Incident[]>(`/api/v1/incidents${suffix}`);
  },

  getIncident: (id: string) => request<IncidentDetail>(`/api/v1/incidents/${id}`),

  createIncident: (payload: {
    title: string;
    description: string;
    client_id: string;
    severity: Severity;
    owner_id?: string | null;
    affected_systems: string[];
  }) =>
    request<Incident>("/api/v1/incidents", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateIncident: (
    id: string,
    payload: {
      version: number;
      title?: string;
      description?: string;
      severity?: Severity;
      status?: IncidentStatus;
      owner_id?: string | null;
      unassign_owner?: boolean;
      affected_systems?: string[];
      resolution_summary?: string;
    }
  ) =>
    request<IncidentDetail>(`/api/v1/incidents/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  addNote: (id: string, message: string) =>
    request<TimelineEvent>(`/api/v1/incidents/${id}/notes`, {
      method: "POST",
      body: JSON.stringify({ message }),
    }),

  uploadAttachment: (id: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Attachment>(`/api/v1/incidents/${id}/attachments`, {
      method: "POST",
      body: form,
    });
  },

  downloadAttachment: async (incidentId: string, attachmentId: string, filename: string) => {
    const token = getStoredToken();
    const res = await fetch(`/api/v1/incidents/${incidentId}/attachments/${attachmentId}/download`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new ApiError(res.status, "Failed to download attachment");
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },

  listNotifications: () => request<NotificationItem[]>("/api/v1/notifications"),
  markNotificationRead: (id: string) =>
    request<NotificationItem>(`/api/v1/notifications/${id}/read`, { method: "POST" }),

  getMetrics: (clientId?: string) => {
    const qs = clientId ? `?client_id=${encodeURIComponent(clientId)}` : "";
    return request<MetricsResponse>(`/api/v1/metrics${qs}`);
  },
};
