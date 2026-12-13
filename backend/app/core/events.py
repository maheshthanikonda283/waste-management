import asyncio
import json
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket


class EventBus:
    """Thread/async-safe WebSocket broadcast hub with duplicate event prevention."""

    def __init__(self, dedup_window: int = 500):
        self._connections: set[WebSocket] = set()
        self._recent_ids: deque[str] = deque(maxlen=dedup_window)
        self._recent_events: deque[dict[str, Any]] = deque(maxlen=100)
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    async def broadcast(self, event_type: str, payload: dict[str, Any], event_id: str | None = None) -> dict[str, Any]:
        eid = event_id or str(uuid.uuid4())
        if eid in self._recent_ids:
            return {"status": "duplicate_skipped", "event_id": eid}

        message = {
            "event_id": eid,
            "type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        self._recent_ids.append(eid)
        self._recent_events.append(message)

        text = json.dumps(message, default=str)
        dead: list[WebSocket] = []
        async with self._lock:
            targets = list(self._connections)
        for ws in targets:
            try:
                await ws.send_text(text)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections.discard(ws)
        return message

    def recent(self, limit: int = 20) -> list[dict[str, Any]]:
        items = list(self._recent_events)
        return items[-limit:]

    @property
    def connection_count(self) -> int:
        return len(self._connections)


event_bus = EventBus()
