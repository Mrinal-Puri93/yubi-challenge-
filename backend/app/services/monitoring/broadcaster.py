"""Redis Pub/Sub + FastAPI WebSocket event broadcaster with graceful degradation."""

import asyncio
from datetime import datetime, timezone
import json
from typing import Any, Optional

from fastapi import WebSocket

from app.core.logging import get_logger
from app.services.redis_service import get_redis_client

logger = get_logger(__name__)

REDIS_MONITORING_CHANNEL = "voiceguard:monitoring:events"


class MonitoringBroadcaster:
    """Manages active WebSocket subscribers and publishes events to Redis Pub/Sub."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)
        self._loop = asyncio.get_running_loop()
        logger.info("WebSocket connected (active=%s)", len(self._connections))

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)
        logger.info("WebSocket disconnected (active=%s)", len(self._connections))

    async def broadcast_local(self, message: dict[str, Any]) -> None:
        """Send an event payload to all connected WebSocket clients."""
        if not self._connections:
            return
        serialized = json.dumps(message, default=str)
        dead: list[WebSocket] = []
        for ws in list(self._connections):
            try:
                await ws.send_text(serialized)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections.discard(ws)

    def publish_redis_event(self, message: dict[str, Any]) -> bool:
        """Publish event to Redis Pub/Sub channel; never raises if Redis is unavailable."""
        try:
            redis_client = get_redis_client()
            redis_client.publish(REDIS_MONITORING_CHANNEL, json.dumps(message, default=str))
            return True
        except Exception as exc:
            logger.debug("Redis publish skipped (%s): %s", type(exc).__name__, exc)
            return False

    def emit_event(self, event_type: str, payload: dict[str, Any]) -> None:
        """Emit a monitoring event to Redis and active WebSockets without blocking persistence."""
        envelope = {
            "event": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        }
        self.publish_redis_event(envelope)

        if not self._connections:
            return

        try:
            running_loop = asyncio.get_running_loop()
            running_loop.create_task(self.broadcast_local(envelope))
            return
        except RuntimeError:
            pass

        if self._loop and self._loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(
                    self.broadcast_local(envelope),
                    self._loop,
                )
            except Exception as exc:
                logger.debug("WebSocket schedule skipped: %s", exc)


broadcaster = MonitoringBroadcaster()
