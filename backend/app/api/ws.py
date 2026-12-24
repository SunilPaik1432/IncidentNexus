import uuid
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

    try:
        while True:
            data = await websocket.receive_json()
            msg_type = data.get("type")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
            elif msg_type == "presence.room" and isinstance(data.get("room"), str):
                await ws_manager.set_room(connection_id, data["room"])
    except WebSocketDisconnect:
        await ws_manager.disconnect(connection_id)
        logger.info("ws_disconnected", user_id=user.id, connection_id=connection_id)
    except Exception as exc:
        await ws_manager.disconnect(connection_id)
        logger.warning("ws_error", user_id=user.id, error=str(exc))
