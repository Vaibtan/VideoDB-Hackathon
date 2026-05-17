"""FastAPI surface: REST, SSE event stream, and the VideoDB webhook sink.

Built via an application factory so tests construct an isolated app with an
injected :class:`~veocrew.common.events.EventBus`, never a process global.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from veocrew.common.domain import CampaignInput
from veocrew.common.events import EventBus
from veocrew.workflows.launcher import WorkflowLauncher


class CampaignCreate(BaseModel):
    """Request body for submitting a source to the crew."""

    url: str
    tenant: str = "default"


class CampaignCreated(BaseModel):
    campaign_id: str


def _default_bus() -> EventBus:
    from veocrew.common.config import get_settings
    from veocrew.common.events import RedisEventBus

    return RedisEventBus(redis_url=get_settings().redis_url)


def _default_launcher() -> WorkflowLauncher:
    from veocrew.common.config import get_settings
    from veocrew.workflows.launcher import TemporalWorkflowLauncher

    settings = get_settings()
    return TemporalWorkflowLauncher(
        address=settings.temporal_address,
        namespace=settings.temporal_namespace,
        task_queue=settings.temporal_task_queue,
    )


def create_app(*, bus: EventBus | None = None, launcher: WorkflowLauncher | None = None) -> FastAPI:
    app = FastAPI(title="VeoCrew", version="0.1.0")

    resolved_bus: EventBus | None = bus
    resolved_launcher: WorkflowLauncher | None = launcher

    def get_bus() -> EventBus:
        # Lazy: an endpoint that never touches the bus (e.g. /healthz) must
        # not force construction of real infra or its configuration.
        nonlocal resolved_bus
        if resolved_bus is None:
            resolved_bus = _default_bus()
        return resolved_bus

    def get_launcher() -> WorkflowLauncher:
        nonlocal resolved_launcher
        if resolved_launcher is None:
            resolved_launcher = _default_launcher()
        return resolved_launcher

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/campaigns", status_code=201, response_model=CampaignCreated)
    async def create_campaign(body: CampaignCreate) -> CampaignCreated:
        campaign_id = f"c-{uuid.uuid4()}"
        await get_launcher().start_campaign(
            CampaignInput(campaign_id=campaign_id, url=body.url, tenant=body.tenant)
        )
        return CampaignCreated(campaign_id=campaign_id)

    @app.get("/campaigns/{campaign_id}/events")
    async def stream_events(campaign_id: str) -> StreamingResponse:
        async def frames() -> AsyncIterator[str]:
            async for event in get_bus().subscribe(campaign_id, last_id="0"):
                yield f"data: {event.model_dump_json()}\n\n"

        return StreamingResponse(frames(), media_type="text/event-stream")

    @app.post("/webhooks/videodb", status_code=202)
    async def videodb_webhook(payload: dict[str, Any]) -> dict[str, bool]:
        # Seam: correlate payload["job_id"] to the waiting Temporal workflow
        # and signal it (Slice 1.2 wires the reconciliation+signal logic).
        return {"received": True}

    return app
