from collections import defaultdict
from uuid import UUID

from fastapi import WebSocket, WebSocketDisconnect


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[UUID, set[WebSocket]] = defaultdict(set)

    async def connect(self, user_id: UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[user_id].add(websocket)

    def disconnect(self, user_id: UUID, websocket: WebSocket) -> None:
        self._connections[user_id].discard(websocket)
        if not self._connections[user_id]:
            del self._connections[user_id]

    async def send_user(self, user_id: UUID, message: dict) -> None:
        for websocket in list(self._connections.get(user_id, set())):
            try:
                await websocket.send_json(message)
            except (RuntimeError, WebSocketDisconnect):
                self.disconnect(user_id, websocket)

    async def broadcast_users(self, user_ids: list[UUID], message: dict) -> None:
        for user_id in user_ids:
            await self.send_user(user_id, message)

    def is_online(self, user_id: UUID) -> bool:
        return bool(self._connections.get(user_id))


connection_manager = ConnectionManager()
