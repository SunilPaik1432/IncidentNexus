import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Columns3, List, Plus, RefreshCw, Search, Server, User as UserIcon } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api, ApiError } from "../lib/api";
import type { Client, Incident, IncidentStatus, Severity, User } from "../types";
import { SeverityBadge, SLABadge, StatusBadge } from "../components/Badges";

interface BoardPageProps {
  refreshSignal: number;
}

const STATUS_COLUMNS: { key: IncidentStatus; label: string; accent: string }[] = [
  { key: "open", label: "Open", accent: "border-t-rose-500" },
  { key: "acknowledged", label: "Acknowledged", accent: "border-t-indigo-500" },
  { key: "investigating", label: "Investigating", accent: "border-t-amber-500" },
  { key: "mitigated", label: "Mitigated", accent: "border-t-cyan-500" },
  { key: "resolved", label: "Resolved", accent: "border-t-emerald-500" },
  { key: "closed", label: "Closed", accent: "border-t-slate-500" },
];

export function BoardPage({ refreshSignal }: BoardPageProps) {
  const { canEdit } = useAuth();
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [clients, setClients] = useState<Client[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"kanban" | "list">("kanban");

  const [clientFilter, setClientFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [searchQuery, setSearchQuery] = useState("");

  const [showCreate, setShowCreate] = useState(false);
  const [newTitle, setNewTitle] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [newClientId, setNewClientId] = useState("");
  const [newSeverity, setNewSeverity] = useState<Severity>("P2");
  const [newOwnerId, setNewOwnerId] = useState("");
  const [newSystems, setNewSystems] = useState("");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const loadMetadata = useCallback(async () => {
    try {
      const [cList, uList] = await Promise.all([api.listClients(), api.listUsers()]);
      setClients(cList);
      setUsers(uList);
      if (cList.length > 0 && !newClientId) {
        setNewClientId(cList[0].id);
      }
    } catch {
      // handled in main fetch
    }
  }, [newClientId]);

  const loadIncidents = useCallback(async () => {
    setError(null);
    try {
      const list = await api.listIncidents({
        client_id: clientFilter || undefined,
        severity: severityFilter || undefined,
        status: statusFilter || undefined,
        q: searchQuery || undefined,
      });
      setIncidents(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load incidents");
    } finally {
      setLoading(false);
    }
  }, [clientFilter, severityFilter, statusFilter, searchQuery]);

  useEffect(() => {
    loadMetadata();
  }, [loadMetadata]);

  useEffect(() => {
    loadIncidents();
  }, [loadIncidents, refreshSignal]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateError(null);
    setCreating(true);
    try {
      await api.createIncident({
        title: newTitle,
        description: newDesc,
        client_id: newClientId,
        severity: newSeverity,
        owner_id: newOwnerId || null,
        affected_systems: newSystems
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      });
      setShowCreate(false);
      setNewTitle("");
      setNewDesc("");
      setNewSystems("");
      setNewOwnerId("");
      await loadIncidents();
    } catch (err) {
      setCreateError(err instanceof ApiError ? err.message : "Failed to create incident");
    } finally {
      setCreating(false);
    }
  };

  const handleQuickStatus = async (inc: Incident, nextStatus: IncidentStatus) => {
    if (nextStatus === inc.status) return;
    setError(null);
    try {
      await api.updateIncident(inc.id, { version: inc.version, status: nextStatus });
      await loadIncidents();
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setError(`Conflict updating ${inc.incident_key}: reloading latest state.`);
        await loadIncidents();
      } else {
        setError(err instanceof ApiError ? err.message : "Failed to update status");
      }
    }
  };

  const visibleColumns = statusFilter
    ? STATUS_COLUMNS.filter((c) => c.key === statusFilter)
    : STATUS_COLUMNS;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Live Incident Board</h1>
          <p className="text-sm text-slate-400">
            Real-time status Kanban, SLA countdowns, and multi-analyst coordination
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg bg-slate-900 border border-slate-700 p-0.5" role="group" aria-label="Board view mode">
            <button
              type="button"
              onClick={() => setViewMode("kanban")}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium transition ${
                viewMode === "kanban" ? "bg-sky-600 text-white" : "text-slate-300 hover:text-white"
              }`}
            >
              <Columns3 className="w-3.5 h-3.5" />
              Kanban
            </button>
            <button
              type="button"
              onClick={() => setViewMode("list")}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium transition ${
                viewMode === "list" ? "bg-sky-600 text-white" : "text-slate-300 hover:text-white"
              }`}
            >
              <List className="w-3.5 h-3.5" />
              List
            </button>
          </div>

          <button
            type="button"
            onClick={loadIncidents}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm border border-slate-700"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
          {canEdit && (
            <button
              type="button"
              onClick={() => setShowCreate(true)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-sm font-semibold"
            >
              <Plus className="w-4 h-4" />
              New Incident
            </button>
          )}
        </div>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 p-4 rounded-xl bg-slate-900 border border-slate-800">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="search"
            aria-label="Search incidents"
            placeholder="Search key, title, description..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:ring-2 focus:ring-sky-500"
          />
        </div>

        <select
          aria-label="Filter by client"
          value={clientFilter}
          onChange={(e) => setClientFilter(e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:ring-2 focus:ring-sky-500"
        >
          <option value="">All Clients</option>
          {clients.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Filter by severity"
          value={severityFilter}
          onChange={(e) => setSeverityFilter(e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:ring-2 focus:ring-sky-500"
        >
          <option value="">All Severities</option>
          <option value="P1">P1 — Critical</option>
          <option value="P2">P2 — High</option>
          <option value="P3">P3 — Medium</option>
          <option value="P4">P4 — Low</option>
        </select>

        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:ring-2 focus:ring-sky-500"
        >
          <option value="">All Statuses</option>
          {STATUS_COLUMNS.map((s) => (
            <option key={s.key} value={s.key}>
              {s.label}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div role="alert" className="p-4 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-200 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="p-8 text-center text-slate-400">Loading incidents...</div>
      ) : viewMode === "kanban" ? (
        <div
          data-testid="kanban-board"
          className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6 gap-4 items-start"
        >
          {visibleColumns.map((col) => {
            const colItems = incidents.filter((i) => i.status === col.key);
            return (
              <section
                key={col.key}
                aria-label={`${col.label} status column`}
                data-status-column={col.key}
                className={`rounded-xl bg-slate-900/90 border border-slate-800 border-t-4 ${col.accent} p-3 space-y-3`}
              >
                <div className="flex items-center justify-between px-1">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-slate-200">
                    {col.label}
                  </h2>
                  <span className="px-2 py-0.5 text-xs font-semibold rounded-full bg-slate-800 text-slate-300">
                    {colItems.length}
                  </span>
                </div>

                {colItems.length === 0 ? (
                  <div className="p-4 rounded-lg border border-dashed border-slate-800 text-center text-xs text-slate-500">
                    No {col.label.toLowerCase()} incidents
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {colItems.map((inc) => (
                      <article
                        key={inc.id}
                        data-incident-key={inc.incident_key}
                        className="p-3 rounded-lg bg-slate-950 border border-slate-800 hover:border-sky-500/40 transition space-y-2"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <Link
                            to={`/incidents/${inc.id}`}
                            className="font-mono text-xs font-bold text-sky-400 hover:underline"
                          >
                            {inc.incident_key}
                          </Link>
                          <SeverityBadge severity={inc.severity} />
                        </div>

                        <Link
                          to={`/incidents/${inc.id}`}
                          className="block text-sm font-semibold text-white hover:text-sky-300 line-clamp-2"
                        >
                          {inc.title}
                        </Link>

                        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-400">
                          <span className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-300">
                            {inc.client.name}
                          </span>
                          {inc.source === "webhook" && (
                            <span className="px-1.5 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/30">
                              Webhook
                            </span>
                          )}
                        </div>

                        <div className="text-[11px] text-slate-400 space-y-1">
                          <div className="flex items-center gap-1 truncate">
                            <UserIcon className="w-3 h-3 shrink-0" />
                            <span>{inc.owner ? inc.owner.full_name : "Unassigned"}</span>
                          </div>
                          {inc.affected_systems.length > 0 && (
                            <div className="flex items-center gap-1 truncate">
                              <Server className="w-3 h-3 shrink-0" />
                              <span className="truncate">{inc.affected_systems.join(", ")}</span>
                            </div>
                          )}
                        </div>

                        <div className="pt-1 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80">
                          <SLABadge incident={inc} />
                          {canEdit && (
                            <select
                              aria-label={`Change status for ${inc.incident_key}`}
                              value={inc.status}
                              onChange={(e) => handleQuickStatus(inc, e.target.value as IncidentStatus)}
                              className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-700 text-[11px] text-slate-200"
                            >
                              {STATUS_COLUMNS.map((s) => (
                                <option key={s.key} value={s.key}>
                                  {s.label}
                                </option>
                              ))}
                            </select>
                          )}
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </section>
            );
          })}
        </div>
      ) : incidents.length === 0 ? (
        <div className="p-10 rounded-xl bg-slate-900 border border-slate-800 text-center text-slate-400">
          No incidents match your current filters.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3">
          {incidents.map((inc) => (
            <Link
              key={inc.id}
              to={`/incidents/${inc.id}`}
              className="block p-4 rounded-xl bg-slate-900 hover:bg-slate-800/80 border border-slate-800 hover:border-sky-500/40 transition"
            >
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-sky-400">{inc.incident_key}</span>
                    <SeverityBadge severity={inc.severity} />
                    <StatusBadge status={inc.status} />
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                      {inc.client.name}
                    </span>
                    {inc.source === "webhook" && (
                      <span className="text-[11px] px-1.5 py-0.5 rounded bg-purple-500/15 text-purple-300 border border-purple-500/30">
                        Webhook
                      </span>
                    )}
                  </div>
                  <h2 className="text-base font-semibold text-white truncate">{inc.title}</h2>
                  <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400">
                    <span className="inline-flex items-center gap-1">
                      <UserIcon className="w-3.5 h-3.5" />
                      {inc.owner ? inc.owner.full_name : "Unassigned"}
                    </span>
                    {inc.affected_systems.length > 0 && (
                      <span className="inline-flex items-center gap-1">
                        <Server className="w-3.5 h-3.5" />
                        {inc.affected_systems.slice(0, 3).join(", ")}
                        {inc.affected_systems.length > 3 && ` +${inc.affected_systems.length - 3}`}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex flex-row lg:flex-col items-center lg:items-end justify-between gap-2 shrink-0">
                  <SLABadge incident={inc} />
                  <span className="text-[11px] text-slate-500">
                    Created {new Date(inc.created_at).toLocaleString()}
                  </span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}

      {/* Create Modal */}
      {showCreate && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Create new incident"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4"
        >
          <div className="w-full max-w-lg rounded-2xl bg-slate-900 border border-slate-700 p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-bold text-white">Create Security Incident</h2>
              <button
                type="button"
                onClick={() => setShowCreate(false)}
                className="text-slate-400 hover:text-white text-sm"
              >
                Cancel
              </button>
            </div>

            {createError && (
              <div role="alert" className="mb-3 p-2.5 rounded-lg bg-rose-500/15 border border-rose-500/40 text-rose-200 text-xs">
                {createError}
              </div>
            )}

            <form onSubmit={handleCreate} className="space-y-3.5">
              <div>
                <label htmlFor="inc-title" className="block text-xs font-medium text-slate-300 mb-1">
                  Title
                </label>
                <input
                  id="inc-title"
                  required
                  minLength={3}
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g., Suspicious outbound C2 beacon from db-prod-02"
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label htmlFor="inc-client" className="block text-xs font-medium text-slate-300 mb-1">
                    Client
                  </label>
                  <select
                    id="inc-client"
                    required
                    value={newClientId}
                    onChange={(e) => setNewClientId(e.target.value)}
                    className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
                  >
                    {clients.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="inc-sev" className="block text-xs font-medium text-slate-300 mb-1">
                    Severity
                  </label>
                  <select
                    id="inc-sev"
                    value={newSeverity}
                    onChange={(e) => setNewSeverity(e.target.value as Severity)}
                    className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
                  >
                    <option value="P1">P1 — Critical (15m Ack / 4h Res)</option>
                    <option value="P2">P2 — High (30m Ack / 8h Res)</option>
                    <option value="P3">P3 — Medium (2h Ack / 24h Res)</option>
                    <option value="P4">P4 — Low (4h Ack / 72h Res)</option>
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="inc-owner" className="block text-xs font-medium text-slate-300 mb-1">
                  Assign Owner (optional)
                </label>
                <select
                  id="inc-owner"
                  value={newOwnerId}
                  onChange={(e) => setNewOwnerId(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
                >
                  <option value="">Unassigned</option>
                  {users
                    .filter((u) => u.role !== "viewer")
                    .map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.full_name} ({u.role})
                      </option>
                    ))}
                </select>
              </div>

              <div>
                <label htmlFor="inc-systems" className="block text-xs font-medium text-slate-300 mb-1">
                  Affected Systems (comma-separated)
                </label>
                <input
                  id="inc-systems"
                  value={newSystems}
                  onChange={(e) => setNewSystems(e.target.value)}
                  placeholder="auth-gw-01, db-prod-02"
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
                />
              </div>

              <div>
                <label htmlFor="inc-desc" className="block text-xs font-medium text-slate-300 mb-1">
                  Description
                </label>
                <textarea
                  id="inc-desc"
                  rows={3}
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="px-4 py-2 rounded-lg bg-slate-800 text-slate-300 text-sm"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-sm font-semibold disabled:opacity-50"
                >
                  {creating ? "Creating..." : "Create Incident"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
