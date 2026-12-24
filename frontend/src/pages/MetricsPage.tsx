import { useEffect, useState } from "react";
import { api, ApiError } from "../lib/api";
import type { Client, MetricsResponse } from "../types";

export function MetricsPage() {
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null);
  const [clients, setClients] = useState<Client[]>([]);
  const [selectedClient, setSelectedClient] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listClients().then(setClients).catch(() => {});
  }, []);

  useEffect(() => {
    setError(null);
    api
      .getMetrics(selectedClient || undefined)
      .then(setMetrics)
      .catch((err) => setError(err instanceof ApiError ? err.message : "Failed to load metrics"));
  }, [selectedClient]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">SOC Performance Metrics</h1>
          <p className="text-sm text-slate-400">Mean Time To Acknowledge (MTTA), MTTR, and SLA compliance</p>
        </div>

        <select
          aria-label="Filter metrics by client"
          value={selectedClient}
          onChange={(e) => setSelectedClient(e.target.value)}
          className="px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-sm text-white"
        >
          <option value="">All Clients</option>
          {clients.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <div role="alert" className="p-4 rounded-xl bg-rose-500/15 border border-rose-500/40 text-rose-200 text-sm">
          {error}
        </div>
      )}

      {!metrics ? (
        <div className="p-8 text-center text-slate-400">Loading metrics...</div>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="p-5 rounded-2xl bg-slate-900 border border-slate-800">
              <div className="text-xs text-slate-400">Total Incidents</div>
              <div className="text-3xl font-bold text-white mt-1">{metrics.total_incidents}</div>
              <div className="text-xs text-slate-400 mt-1">
                {metrics.open_incidents} active &middot; {metrics.resolved_incidents} resolved
              </div>
            </div>

            <div className="p-5 rounded-2xl bg-slate-900 border border-slate-800">
              <div className="text-xs text-slate-400">MTTA (Mean Ack)</div>
              <div className="text-3xl font-bold text-sky-400 mt-1">
                {metrics.mtta_minutes !== null ? `${metrics.mtta_minutes}m` : "—"}
              </div>
              <div className="text-xs text-slate-400 mt-1">Created to Acknowledged</div>
            </div>

            <div className="p-5 rounded-2xl bg-slate-900 border border-slate-800">
              <div className="text-xs text-slate-400">MTTR (Mean Resolve)</div>
              <div className="text-3xl font-bold text-emerald-400 mt-1">
                {metrics.mttr_minutes !== null ? `${metrics.mttr_minutes}m` : "—"}
              </div>
              <div className="text-xs text-slate-400 mt-1">Created to Resolved</div>
            </div>

            <div className="p-5 rounded-2xl bg-slate-900 border border-slate-800">
              <div className="text-xs text-slate-400">Ack SLA Compliance</div>
              <div className="text-3xl font-bold text-white mt-1">
                {metrics.sla_ack_compliance_pct !== null ? `${metrics.sla_ack_compliance_pct}%` : "—"}
              </div>
              <div className="text-xs text-slate-400 mt-1">Within ack deadline</div>
            </div>

            <div className="p-5 rounded-2xl bg-slate-900 border border-slate-800">
              <div className="text-xs text-slate-400">Resolve SLA Compliance</div>
              <div className="text-3xl font-bold text-white mt-1">
                {metrics.sla_resolve_compliance_pct !== null ? `${metrics.sla_resolve_compliance_pct}%` : "—"}
              </div>
              <div className="text-xs text-slate-400 mt-1">Within resolve deadline</div>
            </div>
          </div>

          <div className="p-6 rounded-2xl bg-slate-900 border border-slate-800 overflow-x-auto">
            <h2 className="text-lg font-semibold text-white mb-4">Breakdown by Severity</h2>
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs text-slate-400 uppercase">
                  <th className="py-2.5 pr-4">Severity</th>
                  <th className="py-2.5 pr-4">Total</th>
                  <th className="py-2.5 pr-4">Active</th>
                  <th className="py-2.5 pr-4">MTTA (min)</th>
                  <th className="py-2.5">MTTR (min)</th>
                </tr>
              </thead>
              <tbody>
                {metrics.by_severity.map((row) => (
                  <tr key={row.severity} className="border-b border-slate-800/60">
                    <td className="py-3 pr-4 font-semibold text-white">{row.severity}</td>
                    <td className="py-3 pr-4 text-slate-300">{row.total}</td>
                    <td className="py-3 pr-4 text-slate-300">{row.open_count}</td>
                    <td className="py-3 pr-4 text-sky-300">
                      {row.mtta_minutes !== null ? `${row.mtta_minutes}m` : "—"}
                    </td>
                    <td className="py-3 text-emerald-300">
                      {row.mttr_minutes !== null ? `${row.mttr_minutes}m` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
