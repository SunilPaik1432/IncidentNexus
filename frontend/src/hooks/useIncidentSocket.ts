import { useEffect, useRef, useState } from "react";
import { getStoredToken } from "../lib/api";
import type { ViewerPresence } from "../types";

export type WsStatus = "connecting" | "connected" | "reconnecting" | "disconnected";

interface UseIncidentSocketOptions {
  room: string;
  enabled: boolean;
  onIncidentEvent?: (event: { type: string; incident_id?: string }) => void;
  onNotification?: () => void;
}

export function useIncidentSocket({
  room,
  enabled,
  onIncidentEvent,
  onNotification,
}: UseIncidentSocketOptions) {
  const [status, setStatus] = useState<WsStatus>("disconnected");
  const [viewers, setViewers] = useState<ViewerPresence[]>([]);
  const wsRef = useRef<WebSocket | null>(null);
  const retryRef = useRef<number>(0);
  const roomRef = useRef<string>(room);
  const onIncidentRef = useRef(onIncidentEvent);
  const onNotifRef = useRef(onNotification);

  roomRef.current = room;
  onIncidentRef.current = onIncidentEvent;
  onNotifRef.current = onNotification;

  useEffect(() => {
    if (!enabled) {
      setStatus("disconnected");
      return;
    }

    let cancelled = false;
    let reconnectTimer: number | undefined;
    let pingTimer: number | undefined;

    const connect = () => {
      const token = getStoredToken();
      if (!token || cancelled) return;

      setStatus(retryRef.current > 0 ? "reconnecting" : "connecting");
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const url = `${proto}//${window.location.host}/ws/incidents?token=${encodeURIComponent(token)}&room=${encodeURIComponent(roomRef.current)}`;

      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (cancelled) return;
        const wasReconnect = retryRef.current > 0;
        retryRef.current = 0;
        setStatus("connected");
        if (wasReconnect) {
          onIncidentRef.current?.({ type: "ws.reconnected" });
        }
        pingTimer = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "ping" }));
          }
        }, 25000);
      };

      ws.onmessage = (evt) => {
        try {
          const data = JSON.parse(evt.data);
          if (data.type === "presence.update" && Array.isArray(data.viewers)) {
            setViewers(data.viewers);
          } else if (data.type === "incident.created" || data.type === "incident.updated") {
            onIncidentRef.current?.(data);
          } else if (data.type === "notification.created") {
            onNotifRef.current?.();
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onclose = () => {
        if (pingTimer) window.clearInterval(pingTimer);
        if (cancelled) return;
        setStatus("reconnecting");
        const delayMs = Math.min(15000, 1000 * Math.pow(2, retryRef.current));
        retryRef.current += 1;
        reconnectTimer = window.setTimeout(connect, delayMs);
      };

      ws.onerror = () => {
        ws.close();
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (pingTimer) window.clearInterval(pingTimer);
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      wsRef.current?.close();
      wsRef.current = null;
    };
  }, [enabled]);

  useEffect(() => {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "presence.room", room }));
    }
  }, [room]);

  return { status, viewers };
}
