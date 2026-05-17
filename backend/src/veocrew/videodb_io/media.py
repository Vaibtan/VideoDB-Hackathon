"""Async seam over VideoDB media operations.

The VideoDB SDK is synchronous; activities are async. Each call is therefore
offloaded with ``anyio.to_thread`` so a slow upload/index never blocks the
event loop. Agents depend on the ``MediaClient`` protocol, not the SDK.
"""

from __future__ import annotations

from typing import Protocol, cast

import anyio

from veocrew.videodb_io.client import VideoDBClient


class MediaClient(Protocol):
    async def upload(self, url: str) -> str: ...

    async def index_spoken_words(self, video_id: str) -> None: ...

    async def get_transcript(self, video_id: str) -> str: ...


class VideoDBMedia:
    """:class:`MediaClient` backed by the real VideoDB SDK."""

    def __init__(self, *, client: VideoDBClient | None = None) -> None:
        self._client = client or VideoDBClient()

    async def upload(self, url: str) -> str:
        def _upload() -> str:
            return cast("str", self._client.collection.upload(url=url).id)

        return await anyio.to_thread.run_sync(_upload)

    async def index_spoken_words(self, video_id: str) -> None:
        def _index() -> None:
            video = self._client.collection.get_video(video_id)
            video.index_spoken_words(force=True)

        await anyio.to_thread.run_sync(_index)

    async def get_transcript(self, video_id: str) -> str:
        def _transcript() -> str:
            video = self._client.collection.get_video(video_id)
            return cast("str", video.get_transcript_text())

        return await anyio.to_thread.run_sync(_transcript)
