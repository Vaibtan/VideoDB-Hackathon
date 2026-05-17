"""Shared pytest fixtures.

Tests here are integration-style and exercise public interfaces. External SDKs
(VideoDB, Gemini) are substituted via injected fakes, never via patching of
internal collaborators — see tests/fakes.py.
"""

from __future__ import annotations

import pytest

from veocrew.common.config import Settings

_REQUIRED_ENV = {
    "VIDEO_DB_API_KEY": "vdb-test-key",
    "GEMINI_API_KEY": "gem-test-key",
    "REDIS_URL": "redis://localhost:6380/0",
    "TEMPORAL_ADDRESS": "localhost:7233",
    "PUBLIC_WEBHOOK_BASE": "http://localhost:8000",
}


@pytest.fixture
def settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    """A fully-populated ``Settings`` built from a hermetic environment."""
    for key, value in _REQUIRED_ENV.items():
        monkeypatch.setenv(key, value)
    return Settings()
