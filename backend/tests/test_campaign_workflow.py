"""Behavioral spec for the Temporal CampaignWorkflow.

Exercised on a real (time-skipping) Temporal test environment with an
in-memory event bus + fake media injected into the activities — so the test
asserts the observable narration of the crew, not orchestration internals,
and consumes zero VideoDB quota.
"""

from __future__ import annotations

import uuid

from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from tests.fakes import FakeMediaClient, InMemoryEventBus
from veocrew.activities.crew import CrewActivities
from veocrew.activities.indexer import IndexerActivities
from veocrew.workflows.campaign import CampaignInput, CampaignWorkflow


async def test_campaign_workflow_indexes_source_and_narrates_in_order() -> None:
    bus = InMemoryEventBus()
    crew = CrewActivities(bus=bus)
    indexer = IndexerActivities(
        media=FakeMediaClient(video_id="v-1", transcript="hello world"),
        bus=bus,
    )
    task_queue = f"tq-{uuid.uuid4()}"

    async with (
        await WorkflowEnvironment.start_time_skipping() as env,
        Worker(
            env.client,
            task_queue=task_queue,
            workflows=[CampaignWorkflow],
            activities=[crew.emit_event, indexer.index_source],
        ),
    ):
        result = await env.client.execute_workflow(
            CampaignWorkflow.run,
            CampaignInput(campaign_id="c-1", url="https://example.com/talk"),
            id=f"wf-{uuid.uuid4()}",
            task_queue=task_queue,
        )

    assert result.status == "completed"
    assert result.video_id == "v-1"

    seq = [e.type for e in bus.published]
    assert (
        seq.index("campaign.started")
        < seq.index("indexer.started")
        < seq.index("indexer.indexed")
        < seq.index("campaign.completed")
    )
