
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

# Current trivia setting for each active room.
# Defaults to True when a room has no saved setting.
trivia_settings = {}


@router.websocket("/ws/watch-spaces/{room_id}")
async def watch_space_websocket(
    websocket: WebSocket,
    room_id: int,
    token: str = Query(...)
):
    db: Session = SessionLocal()
    connected = False

    async def handle_disconnect():
        nonlocal connected

        if not connected:
            return

        connected = False

        disconnected_user = manager.disconnect(websocket, room_id)

        if disconnected_user:
            online_participants = manager.get_participants(room_id)

            await manager.broadcast(
                {
                    "type": "user_left",
                    "room_id": room_id,
                    "user": disconnected_user,
                    "online_participants": online_participants,
                },
                room_id,
            )

    try:
        # 1. Validate JWT token
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
            )

            user_id = payload.get("sub")

            if user_id is None:
                await websocket.close(code=1008)
                return

            user_id = int(user_id)

        except (JWTError, ValueError, TypeError):
            await websocket.close(code=1008)
            return

        # 2. Verify that the room exists
        room = (
            db.query(WatchSpace)
            .filter(WatchSpace.id == room_id)
            .first()
        )

        if not room or room.status == "ended":
            await websocket.close(code=1008)
            return

        # 3. Verify active room participation
        participant = (
            db.query(WatchSpaceParticipant)
            .filter(
                WatchSpaceParticipant.watch_space_id == room_id,
                WatchSpaceParticipant.user_id == user_id,
                WatchSpaceParticipant.left_at.is_(None),
            )
            .first()
        )

        if not participant:
            await websocket.close(code=1008)
            return

        # 4. Get authenticated user details
        user = (
            db.query(User)
            .filter(User.id == user_id)
            .first()
        )

        if not user:
            await websocket.close(code=1008)
            return

        # 5. Get current room trivia setting
        trivia_enabled = trivia_settings.setdefault(room_id, True)

        # 6. Accept and register WebSocket connection
        await manager.connect(
            websocket,
            room_id,
            user_id=user_id,
            username=user.username,
        )

        connected = True

        # 7. Get online participants
        online_participants = manager.get_participants(room_id)

        # 8. Send connection confirmation and current settings
        await websocket.send_json(
            {
                "type": "connection",
                "message": "Connected to Watch Space",
                "room_id": room_id,
                "user_id": user_id,
                "online_participants": online_participants,
                "trivia_enabled": trivia_enabled,
            }
        )

        # 9. Notify everyone about the joining participant
        await manager.broadcast(
            {
                "type": "user_joined",
                "room_id": room_id,
                "user": {
                    "user_id": user_id,
                    "username": user.username,
                },
                "online_participants": online_participants,
            },
            room_id,
        )

        # 10. Listen for incoming messages
        while True:
            data = await websocket.receive_json()

            if not isinstance(data, dict):
                await websocket.send_json(
                    {
                        "type": "error",
                        "message": "Invalid message format",
                    }
                )
                continue

            event_type = data.get("type")

            # -----------------------------------------
            # HOST-CONTROLLED AI TRIVIA TOGGLE
            # -----------------------------------------
            if event_type == "trivia_toggle":

                # Only the room host can change trivia settings
                if user_id != room.host_user_id:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Only the host can control AI trivia.",
                        }
                    )
                    continue

                enabled = data.get("enabled")

                if not isinstance(enabled, bool):
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Trivia enabled value must be true or false.",
                        }
                    )
                    continue

                trivia_settings[room_id] = enabled

                # Broadcast updated setting to every participant
                await manager.broadcast(
                    {
                        "type": "trivia_toggle",
                        "room_id": room_id,
                        "user_id": user_id,
                        "enabled": enabled,
                    },
                    room_id,
                )

                continue

            # -----------------------------------------
            # CHAT MESSAGES
            # -----------------------------------------
            if event_type == "chat":

                message_text = data.get("message")

                if not isinstance(message_text, str):
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Message must be text",
                        }
                    )
                    continue

                message_text = message_text.strip()

                if not message_text:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Chat message cannot be empty",
                        }
                    )
                    continue

                if len(message_text) > 1000:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Chat message cannot exceed 1000 characters",
                        }
                    )
                    continue

                chat_message = ChatMessage(
                    watch_space_id=room_id,
                    user_id=user_id,
                    username=user.username,
                    message=message_text,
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
                        "created_at": chat_message.created_at.isoformat(),
                    },
                    room_id,
                )

                continue

            # -----------------------------------------
            # PLAYBACK EVENTS (HOST ONLY)
            # -----------------------------------------
            if event_type in ["play", "pause", "seek"]:

                if user_id != room.host_user_id:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Only the host can control playback.",
                        }
                    )
                    continue

                position = data.get("position", 0)

                if (
                    isinstance(position, bool)
                    or not isinstance(position, (int, float))
                    or position < 0
                ):
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Invalid playback position.",
                        }
                    )
                    continue

                if event_type == "play":
                    status = "playing"
                elif event_type == "pause":
                    status = "paused"
                else:
                    status = manager.get_playback_state(room_id)["status"]

                playback_state = manager.update_playback_state(
                    room_id=room_id,
                    status=status,
                    position=float(position),
                    user_id=user_id,
                )

                await manager.broadcast(
                    {
                        "type": event_type,
                        "room_id": room_id,
                        "user_id": user_id,
                        "position": float(position),
                        "status": playback_state["status"],
                        "updated_at": playback_state["updated_at"],
                    },
                    room_id,
                )

                continue

            # -----------------------------------------
            # PERIODIC PLAYBACK POSITION REPORTS
            # -----------------------------------------
            if event_type == "position":

                if user_id != room.host_user_id:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Only the host can report playback position.",
                        }
                    )
                    continue

                position = data.get("position")

                if (
                    isinstance(position, bool)
                    or not isinstance(position, (int, float))
                    or position < 0
                ):
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Invalid playback position.",
                        }
                    )
                    continue

                current_state = manager.get_playback_state(room_id)

                playback_state = manager.update_playback_state(
                    room_id=room_id,
                    status=current_state["status"],
                    position=float(position),
                    user_id=user_id,
                )

                await manager.broadcast(
                    {
                        "type": "sync",
                        "room_id": room_id,
                        "user_id": user_id,
                        "position": float(position),
                        "status": playback_state["status"],
                        "updated_at": playback_state["updated_at"],
                    },
                    room_id,
                )

                continue

            # -----------------------------------------
            # INVALID EVENTS
            # -----------------------------------------
            await websocket.send_json(
                {
                    "type": "error",
                    "message": "Invalid WebSocket event",
                }
            )

    except WebSocketDisconnect:
        await handle_disconnect()

    except Exception as error:
        print(f"WebSocket error: {error}")
        await handle_disconnect()

    finally:
        db.close()
