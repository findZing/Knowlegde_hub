"""Project Server-Sent Events (SSE) realtime stream router."""

import asyncio
from collections.abc import AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.routers.deps import get_current_actor
from app.schemas.common import ActorContext
from app.services.project_service import ProjectService
from app.services.sse_bus import SSEEvent, get_sse_bus

router = APIRouter(tags=["events"])


@router.get("/projects/{project_id}/events")
async def project_events_stream(
    project_id: UUID,
    request: Request,
    actor: ActorContext = Depends(get_current_actor),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream realtime project updates (`source.*`, `article.*`, `board.*`, `folder.*`) via SSE."""
    await ProjectService(db).require_access(actor, project_id, min_role="viewer")
    bus = get_sse_bus()
    queue = bus.subscribe(project_id)
    heartbeat_sec = float(get_settings().SSE_HEARTBEAT_SECONDS)

    async def event_generator() -> AsyncGenerator[str, None]:
        try:
            connected_evt = SSEEvent(
                event="connected",
                event_id="0",
                data={"project_id": str(project_id), "status": "synced"},
            )
            yield connected_evt.format_sse()
            while True:
                if await request.is_disconnected():
                    break
                try:
                    evt = await asyncio.wait_for(queue.get(), timeout=heartbeat_sec)
                    yield evt.format_sse()
                except TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            bus.unsubscribe(project_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
