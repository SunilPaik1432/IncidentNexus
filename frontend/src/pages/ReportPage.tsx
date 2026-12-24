import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Printer } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { IncidentDetail } from "../types";

export function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const [incident, setIncident] = useState<IncidentDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    api
      .getIncident(id)
      .then(setIncident)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load report"));
  }, [id]);

  if (error) {
    return (
      <div className="p-6 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-200">{error}</div>
    );
  }
  if (!incident) return <div className="p-8 text-center text-slate-400">Loading report...</div>;

  const ackMin =
    incident.acknowledged_at
      ? Math.round(
          (new Date(incident.acknowledged_at).getTime() - new Date(incident.created_at).getTime()) / 60000
        )
      : null;
  const resolveMin =
    incident.resolved_at
      ? Math.round((new Date(incident.resolved_at).getTime() - new Date(incident.created_at).getTime()) / 60000)
      : null;

  return (
    <div className="space-y-6">
      <div className="no-print flex items-center justify-between">
        <Link to={`/incidents/${incident.id}`} className="inline-flex items-center gap-1.5 text-sm text-sky-400 hover:underline">
          <ArrowLeft className="w-4 h-4" />
          Back to Incident
        </Link>
        <button
          type="button"
          onClick={() => window.print()}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-600 hover:bg-sky-500 text-white text-sm font-semibold"
        >
          <Printer className="w-4 h-4" />
          Print / Save PDF
        </button>
      </div>

      <article className="print-container p-8 rounded-2xl bg-slate-900 border border-slate-800 space-y-6">
        <header className="border-b border-slate-700 pb-4">
          <div className="text-xs uppercase tracking-wider text-sky-400 font-semibold">
            IncidentNexus — Post-Incident Report
          </div>
          <h1 className="text-2xl font-bold mt-1">
            {incident.incident_key}: {incident.title}
          </h1>
          <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-400">
            <span>Client: {incident.client.name}</span>
            <span>Severity: {incident.severity}</span>
            <span>Status: {incident.status.toUpperCase()}</span>
            <span>Owner: {incident.owner ? incident.owner.full_name : "Unassigned"}</span>
          </div>
        </header>

        <section className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-xs">
          <div className="p-3 rounded-lg border border-slate-700">
            <div className="text-slate-400">Created</div>
            <div className="font-semibold mt-0.5">{new Date(incident.created_at).toLocaleString()}</div>
          </div>
          <div className="p-3 rounded-lg border border-slate-700">
            <div className="text-slate-400">Time to Acknowledge</div>
            <div className="font-semibold mt-0.5">{ackMin !== null ? `${ackMin} min` : "Pending"}</div>
          </div>
          <div className="p-3 rounded-lg border border-slate-700">
            <div className="text-slate-400">Time to Resolve</div>
            <div className="font-semibold mt-0.5">{resolveMin !== null ? `${resolveMin} min` : "Open"}</div>
          </div>
          <div className="p-3 rounded-lg border border-slate-700">
            <div className="text-slate-400">SLA Outcome</div>
            <div className="font-semibold mt-0.5">
              {incident.sla_ack_breached || incident.sla_resolve_breached ? "Breached" : "Within SLA"}
            </div>
          </div>
        </section>

        <section>
          <h2 className="text-base font-semibold mb-1.5">Incident Description</h2>
          <p className="text-sm whitespace-pre-line opacity-90">{incident.description || "None"}</p>
        </section>

        <section>
          <h2 className="text-base font-semibold mb-1.5">Affected Systems</h2>
          <p className="text-sm opacity-90">
            {incident.affected_systems.length > 0 ? incident.affected_systems.join(", ") : "None recorded"}
          </p>
        </section>

        <section>
          <h2 className="text-base font-semibold mb-1.5">Resolution Summary</h2>
          <p className="text-sm whitespace-pre-line opacity-90">
            {incident.resolution_summary || "No resolution summary recorded yet."}
          </p>
        </section>

        <section>
          <h2 className="text-base font-semibold mb-2">Chronological Timeline</h2>
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-slate-700">
                <th className="py-2 pr-3">Timestamp</th>
                <th className="py-2 pr-3">Actor</th>
                <th className="py-2">Event</th>
              </tr>
            </thead>
            <tbody>
              {incident.timeline_events.map((ev) => (
                <tr key={ev.id} className="border-b border-slate-800/70">
                  <td className="py-2 pr-3 whitespace-nowrap">{new Date(ev.created_at).toLocaleString()}</td>
                  <td className="py-2 pr-3 font-medium">{ev.actor_name}</td>
                  <td className="py-2">{ev.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </article>
    </div>
  );
}
