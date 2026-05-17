"""Behavioral spec for the FastAPI surface."""

from __future__ import annotations

import anyio
from fastapi.testclient import TestClient

from tests.fakes import FakeWorkflowLauncher, InMemoryEventBus
from veocrew.api.app import create_app
from veocrew.common.events import CampaignEvent


def test_healthz_reports_ok() -> None:
    client = TestClient(create_app())

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_campaigns_starts_campaign_workflow() -> None:
    launcher = FakeWorkflowLauncher()
    client = TestClient(create_app(launcher=launcher))

    response = client.post("/campaigns", json={"url": "https://example.com/talk", "tenant": "acme"})

    assert response.status_code == 201
    campaign_id = response.json()["campaign_id"]
    assert campaign_id

    assert len(launcher.started) == 1
    job = launcher.started[0]
    assert job.campaign_id == campaign_id
    assert job.url == "https://example.com/talk"
    assert job.tenant == "acme"


def test_events_endpoint_streams_bus_events_as_sse() -> None:
    bus = InMemoryEventBus()
    anyio.run(
        bus.publish,
        CampaignEvent(campaign_id="c-x", agent="scout", type="campaign.started", payload={}),
    )
    client = TestClient(create_app(bus=bus, launcher=FakeWorkflowLauncher()))

    with client.stream("GET", "/campaigns/c-x/events") as response:
        assert response.status_code == 200
        assert "text/event-stream" in response.headers["content-type"]
        body = "".join(response.iter_text())

    assert body.startswith("data: ")
    assert "campaign.started" in body


def test_videodb_webhook_accepts_callback_and_returns_202() -> None:
    client = TestClient(create_app(bus=InMemoryEventBus()))

    response = client.post(
        "/webhooks/videodb",
        json={"job_id": "job-123", "status": "completed", "video_id": "v-9"},
    )

    assert response.status_code == 202
    assert response.json() == {"received": True}
