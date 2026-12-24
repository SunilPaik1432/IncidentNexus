import { Users, Wifi, WifiOff } from "lucide-react";
import type { WsStatus } from "../hooks/useIncidentSocket";
import type { ViewerPresence } from "../types";

export function PresenceBar({
  viewers,
  wsStatus,
}: {
  viewers: ViewerPresence[];
  wsStatus: WsStatus;
}) {
  const isConnected = wsStatus === "connected";

  return (
    <div className="flex flex-wrap items-center gap-3 text-xs">
      <div
        className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border ${
          isConnected
            ? "bg-emerald-500/10 text-emerald-300 border-emerald-500/30"
            : "bg-amber-500/10 text-amber-300 border-amber-500/30"
        }`}
        role="status"
        aria-live="polite"
      >
        {isConnected ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
        <span>
          {wsStatus === "connected"
            ? "Live Sync"
            : wsStatus === "reconnecting"
              ? "Reconnecting..."
              : wsStatus === "connecting"
                ? "Connecting..."
                : "Offline"}
        </span>
      </div>

      <div
        className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300"
        aria-label={`${viewers.length} active viewers`}
      >
        <Users className="w-3.5 h-3.5 text-sky-400" />
        <span className="font-medium">{viewers.length} viewing</span>
        {viewers.length > 0 && (
          <div className="flex -space-x-1.5">
            {viewers.slice(0, 5).map((v) => (
              <span
                key={v.user_id}
                title={`${v.full_name} (${v.role})`}
                className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-sky-600 text-[10px] font-bold text-white ring-2 ring-slate-900"
              >
                {v.full_name
                  .split(" ")
                  .map((p) => p[0])
                  .slice(0, 2)
                  .join("")}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
