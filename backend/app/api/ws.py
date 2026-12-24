import uuid
from typing import Optional
import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.core.security import decode_access_token
from app.models.entities import User
from app.services.ws_manager import ws_manager

router = APIRouter(tags=["websocket"])
logger = get_logger(__name__)


@router.websocket("/ws/incidents")
async def incidents_websocket(
    websocket: WebSocket,
    token: str = Query(...),
    room: str = Query(default="board"),
    since_seq: Optional[int] = Query(default=None),
):
    try:
        payload = decode_access_token(token)
        user_id = payload.get("sub")
        if not user_id:
            await websocket.close(code=4001)
            return
    except jwt.PyJWTError:
        await websocket.close(code=4001)
        return

    factory = get_session_factory()
    async with factory() as db:
        user = (
            await db.execute(select(User).where(User.id == user_id, User.is_active.is_(True)))
        ).scalar_one_or_none()
        if not user:
            await websocket.close(code=4001)
            return

    connection_id = uuid.uuid4().hex
    await ws_manager.connect(
        connection_id=connection_id,
        websocket=websocket,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        room=room or "board",
    )
    logger.info("ws_connected", user_id=user.id, room=room, connection_id=connection_id)

    if since_seq is not None:
        missed, resync_req, curr_seq = ws_manager.get_events_since(since_seq)
        await websocket.send_json(
            {
                "type": "sync.response",
                "events": missed,
                "resync_required": resync_req,
                "current_seq": curr_seq,
            }
        )

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong", "current_seq": ws_manager.current_seq})
            elif msg_type == "presence.room" and isinstance(data.get("room"), str):
                await ws_manager.set_room(connection_id, data["room"])
            elif msg_type == "sync" and isinstance(data.get("since_seq"), int):
                missed, resync_req, curr_seq = ws_manager.get_events_since(data["since_seq"])
                await websocket.send_json(
                    {
                        "type": "sync.response",
                        "events": missed,
                        "resync_required": resync_req,
                        "current_seq": curr_seq,
                    }
                )
    except WebSocketDisconnect:
        await ws_manager.disconnect(connection_id)
        logger.info("ws_disconnected", user_id=user.id, connection_id=connection_id)
    except Exception as exc:
        await ws_manager.disconnect(connection_id)
        logger.warning("ws_error", user_id=user.id, error=str(exc))
