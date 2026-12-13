"""Project-scoped Server-Sent Events (SSE) in-memory pub/sub bus."""

import asyncio
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from app.core.config import get_settings
from app.schemas.common import ActorSummary


@dataclass(slots=True)
class SSEEvent:
    """Typed realtime event emitted to connected project subscribers."""

    event: str
    event_id: str
    data: dict[str, Any]

    def format_sse(self) -> str:
        """Serialize event to wire-format `text/event-stream` block."""
        payload = json.dumps(self.data, default=str)
        return f"event: {self.event}\nid: {self.event_id}\ndata: {payload}\n\n"


class SSEEventBus:
    """In-memory pub/sub manager fanning out project events to SSE streams."""

    def __init__(self) -> None:
        self._subscribers: dict[UUID, set[asyncio.Queue[SSEEvent]]] = defaultdict(set)

    def subscribe(self, project_id: UUID) -> asyncio.Queue[SSEEvent]:
        """Register a new subscriber queue for a project.

        Args:
            project_id: Target project UUID.

        Returns:
            asyncio.Queue[SSEEvent]: Bounded event queue for this connection.
        """
        queue: asyncio.Queue[SSEEvent] = asyncio.Queue(
            maxsize=get_settings().SSE_QUEUE_MAXSIZE
        )
        self._subscribers[project_id].add(queue)
        return queue

    def unsubscribe(self, project_id: UUID, queue: asyncio.Queue[SSEEvent]) -> None:
        """Remove a subscriber queue when the client disconnects."""
        subs = self._subscribers.get(project_id)
        if not subs:
            return
        subs.discard(queue)
        if not subs:
            self._subscribers.pop(project_id, None)

    async def publish(
        self,
        *,
        project_id: UUID,
        event_name: str,
        entity_type: str,
        entity_id: UUID | str,
        actor: ActorSummary | None = None,
        extra: dict[str, Any] | None = None,
    ) -> SSEEvent:
        """Broadcast an event to all active SSE subscribers of a project.

        Args:
            project_id: Target project UUID.
            event_name: Event name (`article.updated`, `source.crawl_status`, etc.).
            entity_type: Affected domain entity type.
            entity_id: Affected entity ID.
            actor: Optional human or AI Agent actor summary.
            extra: Optional extra fields merged into `data`.

        Returns:
            SSEEvent: Emitted event instance.
        """
        data: dict[str, Any] = {
            "project_id": str(project_id),
            "entity_type": entity_type,
            "entity_id": str(entity_id),
            "timestamp": datetime.now(UTC).isoformat(),
        }
        if actor is not None:
            data["actor"] = actor.model_dump(mode="json")
        if extra:
            data.update(extra)

        event = SSEEvent(event=event_name, event_id=str(uuid4()), data=data)
        for queue in list(self._subscribers.get(project_id, ())):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass
        return event


_sse_bus = SSEEventBus()


def get_sse_bus() -> SSEEventBus:
    """Return global singleton SSEEventBus."""
    return _sse_bus
