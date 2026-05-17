"""Temporal worker entrypoint: ``python -m veocrew.workflows.worker``.

Composition root — wires the real event bus and activities to a Temporal
client and serves the task queue. No business logic lives here.
"""

from __future__ import annotations

import asyncio

import structlog
from temporalio.client import Client
from temporalio.worker import Worker

from veocrew.activities.crew import CrewActivities
from veocrew.activities.indexer import IndexerActivities
from veocrew.common.bootstrap import load_environment
from veocrew.common.config import get_settings
from veocrew.common.events import RedisEventBus
from veocrew.videodb_io.media import VideoDBMedia
from veocrew.workflows.campaign import CampaignWorkflow

_log = structlog.get_logger()


async def main() -> None:
    load_environment()
    settings = get_settings()
    client = await Client.connect(settings.temporal_address, namespace=settings.temporal_namespace)
    bus = RedisEventBus(redis_url=settings.redis_url)
    crew = CrewActivities(bus=bus)
    indexer = IndexerActivities(media=VideoDBMedia(), bus=bus)

    _log.info(
        "worker.starting",
        task_queue=settings.temporal_task_queue,
        temporal=settings.temporal_address,
    )
    worker = Worker(
        client,
        task_queue=settings.temporal_task_queue,
        workflows=[CampaignWorkflow],
        activities=[crew.emit_event, indexer.index_source],
    )
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
