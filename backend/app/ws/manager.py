"""Thread/async-safe registry for concurrent WebSocket connections."""

from __future__ import annotations

import asyncio
import logging
from typing import Dict
from uuid import uuid4

from fastapi import WebSocket

from app.models.chat import ServerEvent

logger = logging.getLogger(__name__)


class WebSocketConnectionManager:
    """Tracks active WebSocket clients safely for multiple simultaneous users."""

    def __init__(self) -> None:
        self._connections: Dict[str, WebSocket] = {}
        self._send_locks: Dict[str, asyncio.Lock] = {}

    @property
    def active_count(self) -> int:
        return len(self._connections)

    async def connect(self, websocket: WebSocket) -> str:
        await websocket.accept()
        client_id = str(uuid4())
        self._connections[client_id] = websocket
        self._send_locks[client_id] = asyncio.Lock()
        logger.info("WebSocket client connected: %s (active=%d)", client_id, self.active_count)
        return client_id

    def disconnect(self, client_id: str) -> None:
        self._connections.pop(client_id, None)
        self._send_locks.pop(client_id, None)
        logger.info("WebSocket client disconnected: %s (active=%d)", client_id, self.active_count)

    async def send_event(self, client_id: str, event: ServerEvent) -> bool:
        """Serialize and send a JSON event to a single client safely.

        Returns False if the client is already disconnected.
        """
        websocket = self._connections.get(client_id)
        lock = self._send_locks.get(client_id)
        if websocket is None or lock is None:
            return False
        async with lock:
            try:
                await websocket.send_text(event.model_dump_json())
                return True
            except Exception:
                logger.debug("Failed sending event to disconnected client %s.", client_id)
                return False
