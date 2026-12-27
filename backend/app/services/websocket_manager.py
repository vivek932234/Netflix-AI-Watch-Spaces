
from fastapi import WebSocket
from typing import Dict, List
import time


class ConnectionManager:

    def __init__(self):
        # Store WebSocket connections by room ID
        self.active_connections: Dict[int, List[dict]] = {}

        # Store the latest playback state for each room
        self.playback_states: Dict[int, dict] = {}

    async def connect(
        self,
        websocket: WebSocket,
        room_id: int,
        user_id=None,
        username=None
    ):
        await websocket.accept()

        if room_id not in self.active_connections:
            self.active_connections[room_id] = []

        self.active_connections[room_id].append({
            "websocket": websocket,
            "user_id": user_id,
            "username": username
        })

    def disconnect(self, websocket: WebSocket, room_id: int):
        if room_id not in self.active_connections:
            return None

        disconnected_user = None

        for connection in self.active_connections[room_id]:
            if connection["websocket"] == websocket:
                disconnected_user = {
                    "user_id": connection["user_id"],
                    "username": connection["username"]
                }
                self.active_connections[room_id].remove(connection)
                break

        if not self.active_connections[room_id]:
            del self.active_connections[room_id]

        if disconnected_user:
            still_connected = any(
                connection["user_id"] == disconnected_user["user_id"]
                for connection in self.active_connections.get(room_id, [])
            )

            if still_connected:
                return None

        return disconnected_user

    def get_participants(self, room_id: int):
        participants = {}

        for connection in self.active_connections.get(room_id, []):
            user_id = connection["user_id"]

            if user_id is not None:
                participants[user_id] = {
                    "user_id": user_id,
                    "username": connection["username"]
                }

        return list(participants.values())

    async def remove_user(self, room_id: int, user_id: int):
        removed = []
        for connection in list(self.active_connections.get(room_id, [])):
            if connection["user_id"] == user_id:
                removed.append(connection["websocket"])
        for websocket in removed:
            try:
                await websocket.close(code=1008)
            except Exception:
                pass
            self.disconnect(websocket, room_id)
        return len(removed)

    async def broadcast(self, message: dict, room_id: int):
        if room_id not in self.active_connections:
            return

        disconnected = []

        for connection in self.active_connections[room_id]:
            websocket = connection["websocket"]

            try:
                await websocket.send_json(message)
            except Exception:
                disconnected.append(websocket)

        for websocket in disconnected:
            self.disconnect(websocket, room_id)

    # Get the current playback state of a room
    def get_playback_state(self, room_id: int):
        if room_id not in self.playback_states:
            self.playback_states[room_id] = {
                "status": "paused",
                "position": 0.0,
                "updated_at": time.time(),
                "updated_by": None
            }

        state = self.playback_states[room_id].copy()
        if state["status"] == "playing":
            state["position"] += max(0.0, time.time() - state["updated_at"])
        return state

    # Update the playback state of a room
    def update_playback_state(
        self,
        room_id: int,
        status: str,
        position: float,
        user_id: int
    ):
        self.playback_states[room_id] = {
            "status": status,
            "position": position,
            "updated_at": time.time(),
            "updated_by": user_id
        }

        return self.playback_states[room_id]


# Shared connection manager
manager = ConnectionManager()
