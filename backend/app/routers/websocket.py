
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from datetime import datetime, timezone
import time
import logging
import uuid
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
logger = logging.getLogger(__name__)

# Current trivia setting for each active room.
# Defaults to True when a room has no saved setting.
trivia_settings = {}
locked_rooms = set()
muted_users = {}


@router.websocket("/ws/watch-spaces/{room_id}")
async def watch_space_websocket(
    websocket: WebSocket,
    room_id: int,
    token: str = Query(...)
):
    db: Session = SessionLocal()
    connected = False
    connection_id = uuid.uuid4().hex

    async def handle_disconnect():
        nonlocal connected

        if not connected:
            return

        connected = False

        disconnected_user = manager.disconnect(websocket, room_id)

        if disconnected_user:
            online_participants = manager.get_participants(room_id)

            if disconnected_user["user_id"] == room.host_user_id:
                remaining = [
                    participant
                    for participant in online_participants
                    if participant["user_id"] != room.host_user_id
                ]
                if remaining:
                    room.host_user_id = remaining[0]["user_id"]
                    new_host = db.query(User).filter(
                        User.id == room.host_user_id
                    ).first()
                    db.commit()
                    manager.update_playback_state(
                        room_id,
                        "paused",
                        manager.get_playback_state(room_id)["position"],
                        room.host_user_id,
                    )
                    await manager.broadcast(
                        {
                            "type": "host_transferred",
                            "room_id": room_id,
                            "new_host_user_id": room.host_user_id,
                            "reason": "host_disconnected",
                            "playback_status": "paused",
                        },
                        room_id,
                    )
                else:
                    manager.update_playback_state(
                        room_id,
                        "paused",
                        manager.get_playback_state(room_id)["position"],
                        room.host_user_id,
                    )
                    await manager.broadcast(
                        {
                            "type": "host_disconnected",
                            "room_id": room_id,
                            "playback_status": "paused",
                        },
                        room_id,
                    )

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

        if room.is_locked and room.host_user_id != user_id:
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

        logger.info(
            "watch_space_websocket_connected",
            extra={
                "room_id": room_id,
                "user_id": user_id,
                "connection_id": connection_id,
            },
        )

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
                "playback_state": manager.get_playback_state(room_id),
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
            logger.info(
                "watch_space_websocket_event",
                extra={
                    "room_id": room_id,
                    "user_id": user_id,
                    "event_type": event_type,
                    "connection_id": connection_id,
                },
            )

            if event_type == "sync_ping":
                await websocket.send_json(
                    {
                        "type": "sync_pong",
                        "room_id": room_id,
                        "client_sent_at": data.get("client_sent_at"),
                        "server_received_at": int(time.time() * 1000),
                    }
                )
                continue

            if event_type == "typing":
                is_typing = data.get("is_typing")
                if not isinstance(is_typing, bool):
                    await websocket.send_json({"type": "error", "message": "is_typing must be true or false"})
                    continue
                await manager.broadcast(
                    {
                        "type": "typing",
                        "room_id": room_id,
                        "user_id": user_id,
                        "username": user.username,
                        "is_typing": is_typing,
                    },
                    room_id,
                )
                continue

            if event_type == "reaction":
                emoji = data.get("emoji")
                if not isinstance(emoji, str) or not emoji.strip() or len(emoji.strip()) > 32:
                    await websocket.send_json({"type": "error", "message": "Invalid emoji reaction"})
                    continue
                await manager.broadcast(
                    {
                        "type": "reaction",
                        "room_id": room_id,
                        "user_id": user_id,
                        "username": user.username,
                        "emoji": emoji.strip(),
                    },
                    room_id,
                )
                continue

            if event_type == "room_lock":
                if user_id != room.host_user_id:
                    await websocket.send_json({"type": "error", "message": "Only the host can lock the room."})
                    continue
                locked = data.get("locked")
                if not isinstance(locked, bool):
                    await websocket.send_json({"type": "error", "message": "locked must be true or false"})
                    continue
                if locked:
                    locked_rooms.add(room_id)
                    room.is_locked = True
                else:
                    locked_rooms.discard(room_id)
                    room.is_locked = False
                db.commit()
                await manager.broadcast(
                    {"type": "room_lock", "room_id": room_id, "locked": locked},
                    room_id,
                )
                continue

            if event_type == "mute_participant":
                if user_id != room.host_user_id:
                    await websocket.send_json({"type": "error", "message": "Only the host can mute participants."})
                    continue
                target_id = data.get("user_id")
                if not isinstance(target_id, int):
                    await websocket.send_json({"type": "error", "message": "Invalid user_id"})
                    continue
                muted = data.get("muted", True)
                if not isinstance(muted, bool):
                    await websocket.send_json({"type": "error", "message": "muted must be true or false"})
                    continue
                muted_users.setdefault(room_id, set())
                if muted:
                    muted_users[room_id].add(target_id)
                else:
                    muted_users[room_id].discard(target_id)
                await manager.broadcast(
                    {"type": "participant_muted", "room_id": room_id, "user_id": target_id, "muted": muted},
                    room_id,
                )
                continue

            if event_type == "transfer_host":
                if user_id != room.host_user_id:
                    await websocket.send_json({"type": "error", "message": "Only the host can transfer host role."})
                    continue
                target_id = data.get("user_id")
                participant = db.query(WatchSpaceParticipant).filter(
                    WatchSpaceParticipant.watch_space_id == room_id,
                    WatchSpaceParticipant.user_id == target_id,
                    WatchSpaceParticipant.left_at.is_(None),
                ).first()
                if not participant:
                    await websocket.send_json({"type": "error", "message": "Target is not an active participant"})
                    continue
                room.host_user_id = target_id
                db.commit()
                await manager.broadcast(
                    {"type": "host_transferred", "room_id": room_id, "new_host_user_id": target_id},
                    room_id,
                )
                continue

            if event_type == "remove_participant":
                if user_id != room.host_user_id:
                    await websocket.send_json({"type": "error", "message": "Only the host can remove participants."})
                    continue
                target_id = data.get("user_id")
                if not isinstance(target_id, int):
                    await websocket.send_json({"type": "error", "message": "Invalid user_id"})
                    continue
                if target_id == room.host_user_id:
                    await websocket.send_json({"type": "error", "message": "The host cannot remove themselves"})
                    continue
                participant = db.query(WatchSpaceParticipant).filter(
                    WatchSpaceParticipant.watch_space_id == room_id,
                    WatchSpaceParticipant.user_id == target_id,
                    WatchSpaceParticipant.left_at.is_(None),
                ).first()
                if not participant:
                    await websocket.send_json({"type": "error", "message": "Target is not an active participant"})
                    continue
                participant.left_at = datetime.now(timezone.utc)
                db.commit()
                await manager.remove_user(room_id, target_id)
                await manager.broadcast(
                    {"type": "participant_removed", "room_id": room_id, "user_id": target_id},
                    room_id,
                )
                continue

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

                if user_id in muted_users.get(room_id, set()):
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "You are muted by the host.",
                        }
                    )
                    continue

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

                if user_id == room.host_user_id:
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
                else:
                    drift_ms = (
                        float(current_state["position"]) - float(position)
                    ) * 1000
                    if abs(drift_ms) > 100:
                        await websocket.send_json(
                            {
                                "type": "sync_correction",
                                "room_id": room_id,
                                "position": float(current_state["position"]),
                                "status": current_state["status"],
                                "drift_ms": drift_ms,
                            }
                        )

                continue

            # -----------------------------------------
            # BUFFERING STATE
            # -----------------------------------------
            if event_type == "buffering":
                if user_id != room.host_user_id:
                    await websocket.send_json(
                        {"type": "error", "message": "Only the host can report buffering."}
                    )
                    continue
                position = data.get("position")
                if (
                    isinstance(position, bool)
                    or not isinstance(position, (int, float))
                    or position < 0
                ):
                    await websocket.send_json(
                        {"type": "error", "message": "Invalid buffering position."}
                    )
                    continue
                playback_state = manager.update_playback_state(
                    room_id=room_id,
                    status="buffering",
                    position=float(position),
                    user_id=user_id,
                )
                await manager.broadcast(
                    {
                        "type": "buffering",
                        "room_id": room_id,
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

    except Exception:
        logger.exception(
            "watch_space_websocket_error",
            extra={
                "room_id": room_id,
                "connection_id": connection_id,
            },
        )
        await handle_disconnect()

    finally:
        logger.info(
            "watch_space_websocket_disconnected",
            extra={
                "room_id": room_id,
                "connection_id": connection_id,
            },
        )
        db.close()
