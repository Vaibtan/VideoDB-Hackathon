"""Behavioral spec for the VideoDB client wrapper."""

from __future__ import annotations

import pytest
from videodb.exceptions import AuthenticationError

from tests.fakes import FakeCollection, FakeConnection, make_connector
from veocrew.common.config import Settings
from veocrew.common.errors import ProviderAuthError
from veocrew.videodb_io.client import VideoDBClient


def test_collection_returned_via_injected_connector(settings: Settings) -> None:
    collection = FakeCollection()
    client = VideoDBClient(
        settings=settings,
        connector=make_connector(FakeConnection(collection)),
    )

    assert client.collection is collection


def test_sdk_authentication_error_is_mapped_to_provider_auth_error(
    settings: Settings,
) -> None:
    client = VideoDBClient(
        settings=settings,
        connector=make_connector(raises=AuthenticationError("bad key")),
    )

    with pytest.raises(ProviderAuthError):
        _ = client.collection
