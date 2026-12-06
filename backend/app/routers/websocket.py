
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.connection import SessionLocal
from app.models import (
    WatchSpace,
    WatchSpaceParticipant,
    User,
    ChatMessage,
)
from app.services.websocket_manager import manager

router = APIRouter(tags=["WebSocket"])


@router.websocket("/ws/watch-spaces/{room_id}")
async def watch_space_websocket(
    websocket: WebSocket,
    room_id: int,
    token: str = Query(...)
):
    db: Session = SessionLocal()

    try:
        # Validate JWT token
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM]
            )

            user_id = payload.get("sub")

            if user_id is None:
                await websocket.close(code=1008)
                return

            user_id = int(user_id)

        except (JWTError, ValueError, TypeError):
            await websocket.close(code=1008)
            return

        # Verify that the room exists
        room = db.query(WatchSpace).filter(
            WatchSpace.id == room_id
        ).first()

        if not room or room.status == "ended":
            await websocket.close(code=1008)
            return

        # Verify that the user is an active participant
        participant = db.query(WatchSpaceParticipant).filter(
            WatchSpaceParticipant.watch_space_id == room_id,
            WatchSpaceParticipant.user_id == user_id,
            WatchSpaceParticipant.left_at.is_(None)
        ).first()

        if not participant:
            await websocket.close(code=1008)
            return

        # Connect participant
        await manager.connect(websocket, room_id)

        await websocket.send_json({
            "type": "connection",
            "message": "Connected to Watch Space",
            "room_id": room_id,
            "user_id": user_id
        })

        # Listen for incoming messages
        while True:
            data = await websocket.receive_json()

            if not isinstance(data, dict):
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid message format"
                })
                continue

            event_type = data.get("type")

            # Handle chat messages
            if event_type == "chat":
                message_text = data.get("message")

                if not isinstance(message_text, str):
                    await websocket.send_json({
                        "type": "error",
                        "message": "Message must be text"
                    })
                    continue

                message_text = message_text.strip()

                if not message_text:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Chat message cannot be empty"
                    })
                    continue

                if len(message_text) > 1000:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Chat message cannot exceed 1000 characters"
                    })
                    continue

                user = db.query(User).filter(
                    User.id == user_id
                ).first()

                if not user:
                    await websocket.send_json({
                        "type": "error",
                        "message": "User not found"
                    })
                    continue

                chat_message = ChatMessage(
                    watch_space_id=room_id,
                    user_id=user_id,
                    username=user.username,
                    message=message_text
                )

                db.add(chat_message)
                db.commit()
                db.refresh(chat_message)

                await manager.broadcast(
                    {
                        "type": "chat",
                        "id": chat_message.id,
                        "room_id": room_id,
                        "user_id": user_id,
                        "username": chat_message.username,
                        "message": chat_message.message,
                        "created_at": chat_message.created_at.isoformat()
                    },
                    room_id
                )

                continue

            # Handle playback events (host only)
            if event_type in ["play", "pause", "seek"]:

                if user_id != room.host_user_id:
                    await websocket.send_json({
                        "type": "error",
                        "message": "Only the host can control playback"
                    })
                    continue

                await manager.broadcast(
                    {
                        "type": event_type,
                        "room_id": room_id,
                        "user_id": user_id,
                        "position": data.get("position", 0)
                    },
                    room_id
                )

                continue

            # Handle invalid events
            await websocket.send_json({
                "type": "error",
                "message": "Invalid WebSocket event"
            })

    except WebSocketDisconnect:
        manager.disconnect(websocket, room_id)

    except Exception:
        db.rollback()
        manager.disconnect(websocket, room_id)

    finally:
        db.close()
