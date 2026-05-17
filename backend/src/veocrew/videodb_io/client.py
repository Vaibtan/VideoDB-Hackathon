"""Thin, injectable wrapper around the VideoDB SDK connection.

The SDK's ``connect`` function is reached through a ``Connector`` seam so
tests exercise the real wrapper code path with a fake connector instead of
the network. The connection is established lazily and reused.
"""

from __future__ import annotations

from typing import Any, Protocol, cast

from veocrew.common.config import Settings, get_settings
from veocrew.common.errors import ProviderAuthError


class _Connection(Protocol):
    def get_collection(self) -> Any: ...


class Connector(Protocol):
    """Matches ``videodb.connect`` — keyword ``api_key`` returning a connection."""

    def __call__(self, *, api_key: str) -> _Connection: ...


def _default_connector(*, api_key: str) -> _Connection:
    import videodb

    # videodb is an untyped dependency (Any) — narrow at this single boundary.
    return cast("_Connection", videodb.connect(api_key=api_key))


class VideoDBClient:
    """Owns the VideoDB connection and exposes the working collection."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        connector: Connector | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._connect: Connector = connector or _default_connector
        self._connection: _Connection | None = None

    @property
    def collection(self) -> Any:
        return self._ensure_connection().get_collection()

    def _ensure_connection(self) -> _Connection:
        if self._connection is None:
            from videodb.exceptions import AuthenticationError

            try:
                self._connection = self._connect(
                    api_key=self._settings.videodb_api_key.get_secret_value()
                )
            except AuthenticationError as exc:
                raise ProviderAuthError(
                    "VideoDB rejected the API key — check VIDEO_DB_API_KEY"
                ) from exc
        return self._connection
