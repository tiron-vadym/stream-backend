from collections import defaultdict
from datetime import datetime, timezone

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[int, set[WebSocket]] = defaultdict(set)

    async def connect(self, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections[user_id].add(websocket)

    def disconnect(self, user_id: int, websocket: WebSocket) -> None:
        user_sockets = self._connections.get(user_id)
        if not user_sockets:
            return
        user_sockets.discard(websocket)
        if not user_sockets:
            self._connections.pop(user_id, None)

    async def broadcast(self, user_ids: set[int], event: str, expedition_id: int, data: dict) -> None:
        payload = {
            "event": event,
            "expedition_id": expedition_id,
            "data": data,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        for user_id in user_ids:
            for websocket in list(self._connections.get(user_id, [])):
                try:
                    await websocket.send_json(payload)
                except Exception:
                    self.disconnect(user_id, websocket)


ws_manager = ConnectionManager()
