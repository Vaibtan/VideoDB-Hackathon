"""Behavioral spec for the Redis Streams event bus.

Integration-style: exercises the real RedisEventBus against the running Redis
(infra/docker-compose.yml). Each test uses a uuid-scoped stream and cleans up.
"""

from __future__ import annotations

import uuid

from veocrew.common.config import Settings
from veocrew.common.events import CampaignEvent, RedisEventBus


async def test_redis_event_bus_round_trips_an_event(settings: Settings) -> None:
    bus = RedisEventBus(redis_url=settings.redis_url)
    campaign_id = f"test-{uuid.uuid4()}"
    event = CampaignEvent(
        campaign_id=campaign_id,
        agent="scout",
        type="campaign.submitted",
        payload={"url": "https://example.com/talk"},
    )

    await bus.publish(event)

    received: CampaignEvent | None = None
    async for item in bus.subscribe(campaign_id, last_id="0"):
        received = item
        break

    await bus.purge(campaign_id)
    await bus.aclose()

    assert received == event
