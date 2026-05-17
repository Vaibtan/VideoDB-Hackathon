"""Hand-written test doubles injected through public seams.

Per the TDD skill's mocking guidance these are *fakes passed via constructor
injection*, never patches of internal collaborators — so tests survive
refactors as long as observable behavior is unchanged.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any

from veocrew.common.domain import CampaignInput
from veocrew.common.events import CampaignEvent


class FakeCollection:
    """Stand-in for a VideoDB ``Collection``."""


class FakeConnection:
    """Stand-in for a VideoDB ``Connection`` exposing only what we use."""

    def __init__(self, collection: FakeCollection) -> None:
        self._collection = collection
        self.get_collection_calls = 0

    def get_collection(self) -> FakeCollection:
        self.get_collection_calls += 1
        return self._collection


class InMemoryEventBus:
    """In-process :class:`EventBus` double for API tests.

    ``subscribe`` replays the campaign's events then completes, so SSE
    endpoints under test terminate deterministically.
    """

    def __init__(self) -> None:
        self.published: list[CampaignEvent] = []
        self._streams: dict[str, list[CampaignEvent]] = defaultdict(list)

    async def publish(self, event: CampaignEvent) -> None:
        self.published.append(event)
        self._streams[event.campaign_id].append(event)

    async def subscribe(
        self, campaign_id: str, *, last_id: str = "$"
    ) -> AsyncIterator[CampaignEvent]:
        for event in list(self._streams[campaign_id]):
            yield event


class FakeMediaClient:
    """In-memory :class:`MediaClient`; records the call sequence."""

    def __init__(
        self,
        *,
        video_id: str = "v-1",
        transcript: str = "",
        already_indexed: bool = False,
    ) -> None:
        self._video_id = video_id
        self._transcript = transcript
        self._already_indexed = already_indexed
        self.calls: list[str] = []

    async def upload(self, url: str) -> str:
        self.calls.append("upload")
        return self._video_id

    async def index_spoken_words(self, video_id: str) -> None:
        self.calls.append("index_spoken_words")
        if self._already_indexed:
            from videodb.exceptions import InvalidRequestError

            raise InvalidRequestError("Spoken word index for video already exists")

    async def get_transcript(self, video_id: str) -> str:
        self.calls.append("get_transcript")
        return self._transcript


class FakeWorkflowLauncher:
    """Records the campaigns it was asked to start."""

    def __init__(self) -> None:
        self.started: list[CampaignInput] = []

    async def start_campaign(self, job: CampaignInput) -> None:
        self.started.append(job)


class FakeGeminiResponse:
    """Mimics ``google.genai`` ``GenerateContentResponse`` (only ``.text``)."""

    def __init__(self, text: str) -> None:
        self.text = text


class FakeGeminiTransport:
    """Records the model/args it was called with; returns a canned response."""

    def __init__(self, *, text: str = "", error: Exception | None = None) -> None:
        self._text = text
        self._error = error
        self.last_model: str | None = None
        self.last_contents: str | None = None
        self.last_json: bool | None = None

    def generate(self, *, model: str, contents: str, json_mode: bool) -> FakeGeminiResponse:
        self.last_model = model
        self.last_contents = contents
        self.last_json = json_mode
        if self._error is not None:
            raise self._error
        return FakeGeminiResponse(self._text)


def make_connector(
    connection: FakeConnection | None = None,
    *,
    raises: Exception | None = None,
) -> Any:
    """Build a connector callable matching ``videodb.connect``'s signature."""

    def _connect(*, api_key: str) -> FakeConnection:
        if raises is not None:
            raise raises
        assert connection is not None
        return connection

    return _connect
