import { useEffect, useState } from "react";
import type { Incident, IncidentStatus, Severity } from "../types";

const SEV_STYLES: Record<Severity, string> = {
  P1: "bg-red-500/20 text-red-300 border-red-500/40",
  P2: "bg-orange-500/20 text-orange-300 border-orange-500/40",
  P3: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  P4: "bg-sky-500/20 text-sky-300 border-sky-500/40",
};

const STATUS_STYLES: Record<IncidentStatus, string> = {
  open: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  acknowledged: "bg-indigo-500/15 text-indigo-300 border-indigo-500/30",
  investigating: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  mitigated: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  resolved: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  closed: "bg-slate-600/25 text-slate-300 border-slate-500/30",
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 text-xs font-semibold rounded border ${SEV_STYLES[severity]}`}
    >
      {severity}
    </span>
  );
}

export function StatusBadge({ status }: { status: IncidentStatus }) {
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 text-xs font-medium rounded-full border capitalize ${STATUS_STYLES[status]}`}
    >
      {status}
    </span>
  );
}

function formatRemaining(ms: number): string {
  const absMin = Math.floor(Math.abs(ms) / 60000);
  if (absMin < 60) return `${absMin}m`;
  const hrs = Math.floor(absMin / 60);
  const mins = absMin % 60;
  return mins > 0 ? `${hrs}h ${mins}m` : `${hrs}h`;
}

export function SLABadge({ incident }: { incident: Incident }) {
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const id = window.setInterval(() => setNow(Date.now()), 30000);
    return () => window.clearInterval(id);
  }, []);

  if (incident.status === "resolved" || incident.status === "closed") {
    const breached = incident.sla_ack_breached || incident.sla_resolve_breached;
    return (
      <span
        className={`inline-flex items-center px-2 py-0.5 text-xs font-medium rounded border ${
          breached
            ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
            : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
        }`}
      >
        {breached ? "SLA Met (Late)" : "SLA Met"}
      </span>
    );
  }

  const checkingAck = !incident.acknowledged_at;
  const targetIso = checkingAck ? incident.ack_deadline : incident.resolve_deadline;
  const label = checkingAck ? "Ack" : "Resolve";
  const targetMs = new Date(targetIso).getTime();
  const diff = targetMs - now;

  const isBreached =
    diff <= 0 || (checkingAck ? incident.sla_ack_breached : incident.sla_resolve_breached);
  const isWarned = checkingAck ? incident.sla_ack_warned : incident.sla_resolve_warned;

  if (isBreached) {
    return (
      <span className="inline-flex items-center px-2 py-0.5 text-xs font-semibold rounded border bg-red-600/25 text-red-200 border-red-500/50">
        {label} Breached ({formatRemaining(diff)} ago)
      </span>
    );
  }

  if (isWarned || diff <= 15 * 60000) {
    return (
      <span className="inline-flex items-center px-2 py-0.5 text-xs font-semibold rounded border bg-amber-500/20 text-amber-200 border-amber-500/40">
        {label} Due in {formatRemaining(diff)}
      </span>
    );
  }

  return (
    <span className="inline-flex items-center px-2 py-0.5 text-xs font-medium rounded border bg-slate-800 text-slate-300 border-slate-700">
      {label} in {formatRemaining(diff)}
    </span>
  );
}
