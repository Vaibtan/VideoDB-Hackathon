"""The campaign event bus.

Agents narrate their work as :class:`CampaignEvent`s on per-campaign Redis
Streams. This is the live read-model the API/UI consume; Temporal remains the
execution source of truth. ``EventBus`` is the seam the rest of the system
depends on so the API can be tested with an in-memory double.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

import redis.asyncio as aioredis
from pydantic import BaseModel, Field


class CampaignEvent(BaseModel):
    """One observable thing an agent did, on one campaign."""

    campaign_id: str
    agent: str
    type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))


@runtime_checkable
class EventBus(Protocol):
    """Publish/subscribe over campaign event streams."""

    async def publish(self, event: CampaignEvent) -> None: ...

    def subscribe(
        self, campaign_id: str, *, last_id: str = "$"
    ) -> AsyncIterator[CampaignEvent]: ...


class RedisEventBus:
    """Redis Streams implementation of :class:`EventBus`.

    One stream per campaign (``veocrew:events:{id}``). The event is stored as a
    single JSON ``data`` field so the schema lives in :class:`CampaignEvent`,
    not in the stream layout.
    """

    _BLOCK_MS = 5_000

    def __init__(self, *, redis_url: str) -> None:
        self._client: aioredis.Redis = aioredis.from_url(redis_url, decode_responses=True)

    @staticmethod
    def _key(campaign_id: str) -> str:
        return f"veocrew:events:{campaign_id}"

    async def publish(self, event: CampaignEvent) -> None:
        await self._client.xadd(self._key(event.campaign_id), {"data": event.model_dump_json()})

    async def subscribe(
        self, campaign_id: str, *, last_id: str = "$"
    ) -> AsyncIterator[CampaignEvent]:
        key = self._key(campaign_id)
        cursor = last_id
        while True:
            response = await self._client.xread({key: cursor}, block=self._BLOCK_MS, count=16)
            if not response:
                continue
            for _stream, entries in response:
                for entry_id, fields in entries:
                    cursor = entry_id
                    yield CampaignEvent.model_validate_json(fields["data"])

    async def purge(self, campaign_id: str) -> None:
        await self._client.delete(self._key(campaign_id))

    async def aclose(self) -> None:
        await self._client.aclose()
