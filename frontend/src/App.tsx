import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { useIncidentSocket } from "./hooks/useIncidentSocket";
import { api } from "./lib/api";
import type { NotificationItem } from "./types";
import { Layout } from "./components/Layout";
import { LoginPage } from "./pages/LoginPage";
import { BoardPage } from "./pages/BoardPage";
import { IncidentDetailPage } from "./pages/IncidentDetailPage";
import { ReportPage } from "./pages/ReportPage";
import { MetricsPage } from "./pages/MetricsPage";

function AuthenticatedShell() {
  const { user, loading } = useAuth();
  const [room, setRoom] = useState("board");
  const [refreshSignal, setRefreshSignal] = useState(0);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const loadNotifications = useCallback(() => {
    if (!user) return;
    api.listNotifications().then(setNotifications).catch(() => {});
  }, [user]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  const { status: wsStatus, viewers } = useIncidentSocket({
    room,
    enabled: Boolean(user),
    onIncidentEvent: useCallback(() => {
      setRefreshSignal((s) => s + 1);
    }, []),
    onNotification: loadNotifications,
  });

  const handleMarkRead = async (id: string) => {
    try {
      await api.markNotificationRead(id);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch {
      // ignore
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-400">
        Initializing IncidentNexus...
      </div>
    );
  }

  if (!user) {
    return <LoginPage />;
  }

  return (
    <Layout
      notifications={notifications}
      onMarkRead={handleMarkRead}
      wsStatus={wsStatus}
      viewers={viewers}
    >
      <Routes>
        <Route path="/" element={<BoardPage refreshSignal={refreshSignal} />} />
        <Route
          path="/incidents/:id"
          element={<IncidentDetailPage refreshSignal={refreshSignal} onSetRoom={setRoom} />}
        />
        <Route path="/incidents/:id/report" element={<ReportPage />} />
        <Route path="/metrics" element={<MetricsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AuthenticatedShell />
      </BrowserRouter>
    </AuthProvider>
  );
}
