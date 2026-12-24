import asyncio
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Any, Optional
from fastapi import WebSocket
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ConnectedClient:
    websocket: WebSocket
    user_id: str
    full_name: str
    email: str
    role: str
    room: str  # "board" or f"incident:{incident_id}"


class WebSocketManager:
    """Manages active WebSocket connections, presence, and sequenced event recovery."""

    def __init__(self, max_event_history: int = 500) -> None:
        self._clients: dict[str, ConnectedClient] = {}
        self._lock = asyncio.Lock()
        self._seq: int = 0
        self._event_log: deque[dict[str, Any]] = deque(maxlen=max_event_history)

    @property
    def current_seq(self) -> int:
        return self._seq

    @property
    def active_connections(self) -> int:
        return len(self._clients)

    def _next_event(self, payload: dict[str, Any], record_history: bool = True) -> dict[str, Any]:
        self._seq += 1
        enriched = {
            **payload,
            "seq": self._seq,
            "event_id": uuid.uuid4().hex[:12],
        }
        if record_history:
            self._event_log.append(enriched)
        return enriched

    def get_events_since(self, since_seq: int) -> tuple[list[dict[str, Any]], bool, int]:
        """Return (missed_events, resync_required, current_seq)."""
        if since_seq < 0:
            return [], True, self._seq
        if not self._event_log:
            resync = since_seq < self._seq
            return [], resync, self._seq
        oldest_seq = self._event_log[0]["seq"]
        if since_seq < oldest_seq - 1:
            return [], True, self._seq
        missed = [evt for evt in self._event_log if evt["seq"] > since_seq]
        return missed, False, self._seq

    async def connect(
        self,
        connection_id: str,
        websocket: WebSocket,
        user_id: str,
        full_name: str,
        email: str,
        role: str,
        room: str = "board",
    ) -> None:
        await websocket.accept()
        async with self._lock:
            self._clients[connection_id] = ConnectedClient(
                websocket=websocket,
                user_id=user_id,
                full_name=full_name,
                email=email,
                role=role,
                room=room,
            )
        await self.broadcast_presence(room)

    async def disconnect(self, connection_id: str) -> None:
        room: Optional[str] = None
        async with self._lock:
            client = self._clients.pop(connection_id, None)
            if client:
                room = client.room
        if room:
            await self.broadcast_presence(room)

    async def set_room(self, connection_id: str, new_room: str) -> None:
        old_room: Optional[str] = None
        async with self._lock:
            client = self._clients.get(connection_id)
            if client:
                old_room = client.room
                client.room = new_room
        if old_room and old_room != new_room:
            await self.broadcast_presence(old_room)
        await self.broadcast_presence(new_room)

    def get_presence_for_room(self, room: str) -> list[dict[str, str]]:
        seen: dict[str, dict[str, str]] = {}
        for client in self._clients.values():
            if client.room == room:
                seen[client.user_id] = {
                    "user_id": client.user_id,
                    "full_name": client.full_name,
                    "email": client.email,
                    "role": client.role,
                }
        return list(seen.values())

    async def broadcast_presence(self, room: str) -> None:
        viewers = self.get_presence_for_room(room)
        await self.broadcast_to_room(
            room,
            {
                "type": "presence.update",
                "room": room,
                "viewers": viewers,
            },
        )

    async def broadcast_to_room(self, room: str, payload: dict[str, Any]) -> None:
        async with self._lock:
            targets = [
                (cid, c.websocket)
                for cid, c in self._clients.items()
                if c.room == room
            ]
        await self._send_batch(targets, payload)

    async def broadcast_all(self, payload: dict[str, Any]) -> None:
        enriched = self._next_event(payload, record_history=True)
        async with self._lock:
            targets = [(cid, c.websocket) for cid, c in self._clients.items()]
        await self._send_batch(targets, enriched)

    async def send_to_user(self, user_id: str, payload: dict[str, Any]) -> None:
        enriched = self._next_event(payload, record_history=False)
        async with self._lock:
            targets = [
                (cid, c.websocket)
                for cid, c in self._clients.items()
                if c.user_id == user_id
            ]
        await self._send_batch(targets, enriched)

    async def _send_batch(self, targets: list[tuple[str, WebSocket]], payload: dict[str, Any]) -> None:
        dead: list[str] = []
        for cid, ws in targets:
            try:
                await ws.send_json(payload)
            except Exception as exc:
                logger.warning("ws_send_failed", connection_id=cid, error=str(exc))
                dead.append(cid)
        if dead:
            async with self._lock:
                for cid in dead:
                    self._clients.pop(cid, None)


ws_manager = WebSocketManager()
