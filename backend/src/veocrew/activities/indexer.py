"""Indexer activity — VideoDB perception for a source.

Uploads the source, builds the spoken-word index, and returns the video id
plus a transcript excerpt for downstream agents. Collaborators (media client,
event bus) are injected so the activity is exercised with fakes in tests.
"""

from __future__ import annotations

from temporalio import activity

from veocrew.common.domain import IndexInput, IndexResult
from veocrew.common.events import CampaignEvent, EventBus
from veocrew.videodb_io.media import MediaClient

_EXCERPT_CHARS = 500


class IndexerActivities:
    def __init__(self, *, media: MediaClient, bus: EventBus) -> None:
        self._media = media
        self._bus = bus

    @activity.defn(name="index_source")
    async def index_source(self, job: IndexInput) -> IndexResult:
        await self._emit(job.campaign_id, "indexer.started", {"url": job.url})

        video_id = await self._media.upload(job.url)
        await self._index_idempotently(video_id)
        transcript = await self._media.get_transcript(video_id)

        await self._emit(
            job.campaign_id,
            "indexer.indexed",
            {"video_id": video_id, "transcript_chars": len(transcript)},
        )
        return IndexResult(
            video_id=video_id,
            transcript_excerpt=transcript[:_EXCERPT_CHARS],
        )

    async def _index_idempotently(self, video_id: str) -> None:
        from videodb.exceptions import InvalidRequestError

        try:
            await self._media.index_spoken_words(video_id)
        except InvalidRequestError as exc:
            if "already exists" not in str(exc):
                raise
            # Already indexed — re-running a campaign must be a no-op here.

    async def _emit(self, campaign_id: str, event_type: str, payload: dict[str, object]) -> None:
        await self._bus.publish(
            CampaignEvent(
                campaign_id=campaign_id,
                agent="indexer",
                type=event_type,
                payload=payload,
            )
        )
