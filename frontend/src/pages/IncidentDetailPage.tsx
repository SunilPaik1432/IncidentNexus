import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Download,
  FileText,
  Paperclip,
  Printer,
  Send,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { api, ApiError } from "../lib/api";
import type { IncidentDetail, IncidentStatus, Severity, User } from "../types";
import { SeverityBadge, SLABadge, StatusBadge } from "../components/Badges";

interface IncidentDetailPageProps {
  refreshSignal: number;
  onSetRoom: (room: string) => void;
}

export function IncidentDetailPage({ refreshSignal, onSetRoom }: IncidentDetailPageProps) {
  const { id } = useParams<{ id: string }>();
  const { canEdit } = useAuth();

  const [incident, setIncident] = useState<IncidentDetail | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const [statusVal, setStatusVal] = useState<IncidentStatus>("open");
  const [severityVal, setSeverityVal] = useState<Severity>("P2");
  const [ownerVal, setOwnerVal] = useState<string>("");
  const [resSummary, setResSummary] = useState<string>("");
  const [saving, setSaving] = useState(false);

  const [noteText, setNoteText] = useState("");
  const [postingNote, setPostingNote] = useState(false);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    if (id) {
      onSetRoom(`incident:${id}`);
    }
    return () => {
      onSetRoom("board");
    };
  }, [id, onSetRoom]);

  const loadData = useCallback(async () => {
    if (!id) return;
    setError(null);
    try {
      const [detail, userList] = await Promise.all([api.getIncident(id), api.listUsers()]);
      setIncident(detail);
      setUsers(userList);
      setStatusVal(detail.status);
      setSeverityVal(detail.severity);
      setOwnerVal(detail.owner_id || "");
      setResSummary(detail.resolution_summary || "");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load incident");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadData();
  }, [loadData, refreshSignal]);

  const handleSaveChanges = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!incident) return;
    setSaving(true);
    setError(null);
    setActionMsg(null);
    try {
      const updated = await api.updateIncident(incident.id, {
        version: incident.version,
        status: statusVal,
        severity: severityVal,
        owner_id: ownerVal || undefined,
        unassign_owner: !ownerVal && Boolean(incident.owner_id),
        resolution_summary: resSummary,
      });
      setIncident(updated);
      setActionMsg("Incident updated.");
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setError("Conflict detected: another analyst updated this incident. Reloading latest state...");
        await loadData();
      } else {
        setError(err instanceof ApiError ? err.message : "Failed to update incident");
      }
    } finally {
      setSaving(false);
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!incident || !noteText.trim()) return;
    setPostingNote(true);
    setError(null);
    try {
      await api.addNote(incident.id, noteText);
      setNoteText("");
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to post note");
    } finally {
      setPostingNote(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !incident) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadAttachment(incident.id, file);
      await loadData();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to upload attachment");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  if (loading) return <div className="p-8 text-center text-slate-400">Loading incident details...</div>;
  if (!incident) {
    return (
      <div className="p-6 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-200">
        {error || "Incident not found"}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-sky-400 hover:underline">
          <ArrowLeft className="w-4 h-4" />
          Back to Incident Board
        </Link>

        <Link
          to={`/incidents/${incident.id}/report`}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-sm border border-slate-700"
        >
          <Printer className="w-4 h-4" />
          Printable Post-Incident Report
        </Link>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-200 text-sm">
          {error}
        </div>
      )}
      {actionMsg && (
        <div role="status" className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/40 text-emerald-200 text-sm">
          {actionMsg}
        </div>
      )}

      {/* Header card */}
      <div className="p-6 rounded-2xl bg-slate-900 border border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono text-sm font-bold text-sky-400">{incident.incident_key}</span>
            <SeverityBadge severity={incident.severity} />
            <StatusBadge status={incident.status} />
            <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
              {incident.client.name}
            </span>
            <span className="text-xs text-slate-500">v{incident.version}</span>
          </div>
          <SLABadge incident={incident} />
        </div>

        <h1 className="text-2xl font-bold text-white">{incident.title}</h1>
        <p className="text-sm text-slate-300 whitespace-pre-line">{incident.description || "No description provided."}</p>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-3 border-t border-slate-800 text-xs">
          <div>
            <span className="text-slate-400 block">Ack Deadline</span>
            <span className="text-slate-200 font-medium">{new Date(incident.ack_deadline).toLocaleString()}</span>
          </div>
          <div>
            <span className="text-slate-400 block">Resolve Deadline</span>
            <span className="text-slate-200 font-medium">{new Date(incident.resolve_deadline).toLocaleString()}</span>
          </div>
          <div>
            <span className="text-slate-400 block">Acknowledged At</span>
            <span className="text-slate-200 font-medium">
              {incident.acknowledged_at ? new Date(incident.acknowledged_at).toLocaleString() : "Pending"}
            </span>
          </div>
          <div>
            <span className="text-slate-400 block">Affected Systems</span>
            <span className="text-slate-200 font-medium">
              {incident.affected_systems.length > 0 ? incident.affected_systems.join(", ") : "None listed"}
            </span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 cols: Timeline & Notes */}
        <div className="lg:col-span-2 space-y-6">
          <div className="p-6 rounded-2xl bg-slate-900 border border-slate-800 space-y-4">
            <h2 className="text-lg font-semibold text-white">Attributed Timeline</h2>
            <div className="space-y-3">
              {incident.timeline_events.map((ev) => (
                <div key={ev.id} className="p-3 rounded-xl bg-slate-950 border border-slate-800 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400 mb-1">
                    <span className="font-semibold text-sky-300">{ev.actor_name}</span>
                    <span>{new Date(ev.created_at).toLocaleString()}</span>
                  </div>
                  <p className="text-slate-200 whitespace-pre-line">{ev.message}</p>
                </div>
              ))}
            </div>

            {canEdit && (
              <form onSubmit={handleAddNote} className="pt-3 border-t border-slate-800 space-y-2">
                <label htmlFor="note-input" className="block text-xs font-medium text-slate-300">
                  Add Investigation Note
                </label>
                <div className="flex gap-2">
                  <input
                    id="note-input"
                    value={noteText}
                    onChange={(e) => setNoteText(e.target.value)}
                    placeholder="Document IOCs, containment actions, or handoff notes..."
                    className="flex-1 px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white"
                  />
                  <button
                    type="submit"
                    disabled={postingNote || !noteText.trim()}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-sm font-semibold disabled:opacity-50"
                  >
                    <Send className="w-4 h-4" />
                    Post
                  </button>
                </div>
              </form>
            )}
          </div>

          {/* Attachments */}
          <div className="p-6 rounded-2xl bg-slate-900 border border-slate-800 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-semibold text-white">Evidence & Attachments</h2>
              {canEdit && (
                <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-200 border border-slate-700 cursor-pointer">
                  <Paperclip className="w-3.5 h-3.5" />
                  {uploading ? "Uploading..." : "Upload File"}
                  <input type="file" className="hidden" onChange={handleFileUpload} disabled={uploading} />
                </label>
              )}
            </div>

            {incident.attachments.length === 0 ? (
              <p className="text-xs text-slate-400">No attachments uploaded yet.</p>
            ) : (
              <div className="space-y-2">
                {incident.attachments.map((att) => (
                  <div
                    key={att.id}
                    className="flex items-center justify-between p-3 rounded-lg bg-slate-950 border border-slate-800 text-xs"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <FileText className="w-4 h-4 text-sky-400 shrink-0" />
                      <div className="min-w-0">
                        <div className="font-medium text-slate-200 truncate">{att.original_filename}</div>
                        <div className="text-slate-400">
                          {(att.size_bytes / 1024).toFixed(1)} KB &middot; {att.uploaded_by_name}
                        </div>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => api.downloadAttachment(incident.id, att.id, att.original_filename)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-sky-300"
                    >
                      <Download className="w-3.5 h-3.5" />
                      Download
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right col: Triage & Workflow controls */}
        <div className="space-y-6">
          <form
            onSubmit={handleSaveChanges}
            className="p-6 rounded-2xl bg-slate-900 border border-slate-800 space-y-4"
          >
            <h2 className="text-lg font-semibold text-white">Triage & Ownership</h2>

            <div>
              <label htmlFor="detail-status" className="block text-xs font-medium text-slate-300 mb-1">
                Status
              </label>
              <select
                id="detail-status"
                disabled={!canEdit}
                value={statusVal}
                onChange={(e) => setStatusVal(e.target.value as IncidentStatus)}
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white disabled:opacity-60"
              >
                <option value="open">Open</option>
                <option value="acknowledged">Acknowledged</option>
                <option value="investigating">Investigating</option>
                <option value="mitigated">Mitigated</option>
                <option value="resolved">Resolved</option>
                <option value="closed">Closed</option>
              </select>
            </div>

            <div>
              <label htmlFor="detail-sev" className="block text-xs font-medium text-slate-300 mb-1">
                Severity
              </label>
              <select
                id="detail-sev"
                disabled={!canEdit}
                value={severityVal}
                onChange={(e) => setSeverityVal(e.target.value as Severity)}
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white disabled:opacity-60"
              >
                <option value="P1">P1 — Critical</option>
                <option value="P2">P2 — High</option>
                <option value="P3">P3 — Medium</option>
                <option value="P4">P4 — Low</option>
              </select>
            </div>

            <div>
              <label htmlFor="detail-owner" className="block text-xs font-medium text-slate-300 mb-1">
                Assigned Owner
              </label>
              <select
                id="detail-owner"
                disabled={!canEdit}
                value={ownerVal}
                onChange={(e) => setOwnerVal(e.target.value)}
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white disabled:opacity-60"
              >
                <option value="">Unassigned</option>
                {users
                  .filter((u) => u.role !== "viewer")
                  .map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.full_name}
                    </option>
                  ))}
              </select>
            </div>

            <div>
              <label htmlFor="detail-res" className="block text-xs font-medium text-slate-300 mb-1">
                Resolution Summary
              </label>
              <textarea
                id="detail-res"
                rows={4}
                disabled={!canEdit}
                value={resSummary}
                onChange={(e) => setResSummary(e.target.value)}
                placeholder="Root cause, containment steps, and lessons learned..."
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-white disabled:opacity-60"
              />
            </div>

            {canEdit ? (
              <button
                type="submit"
                disabled={saving}
                className="w-full py-2.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-sm font-semibold disabled:opacity-50"
              >
                {saving ? "Saving..." : "Save Changes"}
              </button>
            ) : (
              <p className="text-xs text-slate-400">Read-only viewer role: editing disabled.</p>
            )}
          </form>
        </div>
      </div>
    </div>
  );
}
