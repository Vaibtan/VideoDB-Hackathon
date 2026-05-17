"""Behavioral spec for the Indexer activity."""

from __future__ import annotations

from tests.fakes import FakeMediaClient, InMemoryEventBus
from veocrew.activities.indexer import IndexerActivities
from veocrew.common.domain import IndexInput


async def test_index_source_uploads_indexes_and_returns_result() -> None:
    media = FakeMediaClient(video_id="v-42", transcript="hello world " * 50)
    indexer = IndexerActivities(media=media, bus=InMemoryEventBus())

    result = await indexer.index_source(
        IndexInput(campaign_id="c-1", url="https://example.com/talk")
    )

    assert result.video_id == "v-42"
    assert "hello world" in result.transcript_excerpt
    assert media.calls == ["upload", "index_spoken_words", "get_transcript"]


async def test_index_source_emits_started_and_indexed_events() -> None:
    bus = InMemoryEventBus()
    media = FakeMediaClient(video_id="v-7", transcript="abc")
    indexer = IndexerActivities(media=media, bus=bus)

    await indexer.index_source(IndexInput(campaign_id="c-9", url="u"))

    started = [e for e in bus.published if e.type == "indexer.started"]
    indexed = [e for e in bus.published if e.type == "indexer.indexed"]
    assert started and started[0].campaign_id == "c-9"
    assert started[0].agent == "indexer"
    assert indexed and indexed[0].campaign_id == "c-9"
    assert indexed[0].payload["video_id"] == "v-7"


async def test_index_source_is_idempotent_when_already_indexed() -> None:
    media = FakeMediaClient(video_id="v-x", transcript="already there", already_indexed=True)
    indexer = IndexerActivities(media=media, bus=InMemoryEventBus())

    result = await indexer.index_source(IndexInput(campaign_id="c-1", url="u"))

    assert result.video_id == "v-x"
    assert result.transcript_excerpt == "already there"
