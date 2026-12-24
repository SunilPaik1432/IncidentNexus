import { useEffect, useRef, useState } from "react";
import { getStoredToken } from "../lib/api";
import type { ViewerPresence } from "../types";

export type WsStatus = "connecting" | "connected" | "reconnecting" | "disconnected";

interface UseIncidentSocketOptions {
  room: string;
  enabled: boolean;
  onIncidentEvent?: (event: { type: string; incident_id?: string; seq?: number }) => void;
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
  const lastSeqRef = useRef<number>(0);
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

    const handleOrderedEvent = (data: { type: string; incident_id?: string; seq?: number }) => {
      if (typeof data.seq === "number") {
        if (data.seq <= lastSeqRef.current) {
          return;
        }
        lastSeqRef.current = data.seq;
      }
      if (data.type === "incident.created" || data.type === "incident.updated") {
        onIncidentRef.current?.(data);
      } else if (data.type === "notification.created") {
        onNotifRef.current?.();
      }
    };

    const connect = () => {
      const token = getStoredToken();
      if (!token || cancelled) return;

      const isReconnect = retryRef.current > 0;
      setStatus(isReconnect ? "reconnecting" : "connecting");
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const sinceParam = isReconnect && lastSeqRef.current > 0 ? `&since_seq=${lastSeqRef.current}` : "";
      const url = `${proto}//${window.location.host}/ws/incidents?token=${encodeURIComponent(token)}&room=${encodeURIComponent(roomRef.current)}${sinceParam}`;

      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        if (cancelled) return;
        const wasReconnect = retryRef.current > 0;
        retryRef.current = 0;
        setStatus("connected");
        if (wasReconnect && lastSeqRef.current === 0) {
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
          } else if (data.type === "sync.response") {
            if (Array.isArray(data.events)) {
              for (const missed of data.events) {
                handleOrderedEvent(missed);
              }
            }
            if (data.resync_required) {
              onIncidentRef.current?.({ type: "ws.reconnected" });
            }
            if (typeof data.current_seq === "number" && data.current_seq > lastSeqRef.current) {
              lastSeqRef.current = data.current_seq;
            }
          } else if (data.type === "pong" && typeof data.current_seq === "number") {
            if (data.current_seq > lastSeqRef.current) {
              ws.send(JSON.stringify({ type: "sync", since_seq: lastSeqRef.current }));
            }
          } else {
            handleOrderedEvent(data);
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
