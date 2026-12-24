import React, { useState } from "react";
import { Link, useLocation } from "react-router-dom";
import {
  Activity,
  Bell,
  LogOut,
  Menu,
  ShieldAlert,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import type { NotificationItem } from "../types";
import type { WsStatus } from "../hooks/useIncidentSocket";
import type { ViewerPresence } from "../types";
import { PresenceBar } from "./PresenceBar";

interface LayoutProps {
  children: React.ReactNode;
  notifications: NotificationItem[];
  onMarkRead: (id: string) => void;
  wsStatus: WsStatus;
  viewers: ViewerPresence[];
}

export function Layout({
  children,
  notifications,
  onMarkRead,
  wsStatus,
  viewers,
}: LayoutProps) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [notifOpen, setNotifOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const navLinkClass = (path: string) =>
    `px-3 py-1.5 rounded-md text-sm font-medium transition ${
      location.pathname === path
        ? "bg-sky-500/15 text-sky-300 border border-sky-500/30"
        : "text-slate-300 hover:text-white hover:bg-slate-800"
    }`;

  return (
    <div className="min-h-screen flex flex-col bg-slate-950 text-slate-100">
      <header className="no-print sticky top-0 z-30 border-b border-slate-800 bg-slate-900/95 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-6">
            <Link to="/" className="flex items-center gap-2.5 text-white font-semibold tracking-tight">
              <ShieldAlert className="w-6 h-6 text-sky-400" />
              <span>IncidentNexus</span>
            </Link>
            <nav className="hidden md:flex items-center gap-2" aria-label="Main navigation">
              <Link to="/" className={navLinkClass("/")}>
                Incident Board
              </Link>
              <Link to="/metrics" className={navLinkClass("/metrics")}>
                <span className="inline-flex items-center gap-1.5">
                  <Activity className="w-4 h-4" />
                  MTTA / MTTR Metrics
                </span>
              </Link>
            </nav>
          </div>

          <div className="hidden md:flex items-center gap-4">
            <PresenceBar viewers={viewers} wsStatus={wsStatus} />

            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((v) => !v)}
                aria-label="Toggle notifications"
                className="relative p-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 px-1.5 py-0.2 bg-rose-500 text-white text-[10px] font-bold rounded-full">
                    {unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div
                  role="dialog"
                  aria-label="Notifications"
                  className="absolute right-0 mt-2 w-80 sm:w-96 max-h-96 overflow-y-auto rounded-xl bg-slate-900 border border-slate-700 shadow-2xl p-3 space-y-2 z-50"
                >
                  <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                    <span className="text-sm font-semibold">Notifications</span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-xs text-slate-400 hover:text-white"
                    >
                      Close
                    </button>
                  </div>
                  {notifications.length === 0 ? (
                    <p className="text-xs text-slate-400 py-4 text-center">No notifications yet.</p>
                  ) : (
                    notifications.map((n) => (
                      <div
                        key={n.id}
                        className={`p-2.5 rounded-lg border text-xs ${
                          n.is_read
                            ? "bg-slate-950/60 border-slate-800 text-slate-400"
                            : "bg-sky-950/30 border-sky-500/30 text-slate-100"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <span className="font-semibold text-slate-200">{n.subject}</span>
                          {!n.is_read && (
                            <button
                              type="button"
                              onClick={() => onMarkRead(n.id)}
                              className="text-sky-400 hover:underline shrink-0"
                            >
                              Mark read
                            </button>
                          )}
                        </div>
                        <p className="mt-1 whitespace-pre-line text-slate-300">{n.body}</p>
                        {n.incident_id && (
                          <Link
                            to={`/incidents/${n.incident_id}`}
                            onClick={() => setNotifOpen(false)}
                            className="inline-block mt-1.5 text-sky-400 hover:underline"
                          >
                            View incident &rarr;
                          </Link>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>

            {user && (
              <div className="flex items-center gap-2 pl-2 border-l border-slate-800">
                <div className="text-right">
                  <div className="text-xs font-medium text-white">{user.full_name}</div>
                  <div className="text-[11px] uppercase tracking-wider text-sky-400">{user.role}</div>
                </div>
                <button
                  type="button"
                  onClick={logout}
                  aria-label="Sign out"
                  className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((v) => !v)}
            className="md:hidden p-2 rounded-lg text-slate-300 hover:bg-slate-800"
            aria-label="Toggle mobile menu"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {mobileMenuOpen && (
          <div className="md:hidden border-t border-slate-800 px-4 py-3 space-y-3 bg-slate-900">
            <PresenceBar viewers={viewers} wsStatus={wsStatus} />
            <div className="flex flex-col gap-1">
              <Link to="/" onClick={() => setMobileMenuOpen(false)} className={navLinkClass("/")}>
                Incident Board
              </Link>
              <Link
                to="/metrics"
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass("/metrics")}
              >
                MTTA / MTTR Metrics
              </Link>
            </div>
            {user && (
              <div className="flex items-center justify-between pt-2 border-t border-slate-800 text-xs">
                <span>
                  {user.full_name} ({user.role})
                </span>
                <button type="button" onClick={logout} className="text-rose-400 font-medium">
                  Sign out
                </button>
              </div>
            )}
          </div>
        )}
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">{children}</main>
    </div>
  );
}
