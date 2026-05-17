"""Behavioral spec for VeoCrew configuration loading."""

from __future__ import annotations

import pytest

from veocrew.common.config import SandboxTier, Settings, get_settings
from veocrew.common.errors import ConfigError

REQUIRED_ENV = {
    "VIDEO_DB_API_KEY": "vdb-key",
    "GEMINI_API_KEY": "gem-key",
    "REDIS_URL": "redis://localhost:6380/0",
    "TEMPORAL_ADDRESS": "localhost:7233",
    "PUBLIC_WEBHOOK_BASE": "http://localhost:8000",
}


def _set_env(monkeypatch: pytest.MonkeyPatch, env: dict[str, str]) -> None:
    for key, value in env.items():
        monkeypatch.setenv(key, value)


def test_settings_loads_required_values_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_env(monkeypatch, REQUIRED_ENV)

    settings = Settings()

    assert settings.videodb_api_key.get_secret_value() == "vdb-key"
    assert settings.gemini_api_key.get_secret_value() == "gem-key"
    assert settings.redis_url == "redis://localhost:6380/0"
    assert settings.temporal_address == "localhost:7233"
    assert settings.public_webhook_base == "http://localhost:8000"
    # Sandbox lifecycle defaults (Decision #15) applied when unset.
    assert settings.sandbox_default_tier is SandboxTier.SMALL
    assert settings.sandbox_idle_timeout_seconds == 300


def test_infra_endpoints_default_to_local_when_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Only the irreducible secrets are provided.
    monkeypatch.setenv("VIDEO_DB_API_KEY", "vdb-key")
    monkeypatch.setenv("GEMINI_API_KEY", "gem-key")
    for infra_key in ("REDIS_URL", "TEMPORAL_ADDRESS", "PUBLIC_WEBHOOK_BASE"):
        monkeypatch.delenv(infra_key, raising=False)

    settings = Settings()

    assert settings.redis_url == "redis://localhost:6380/0"
    assert settings.temporal_address == "localhost:7233"
    assert settings.public_webhook_base == "http://localhost:8000"


def test_missing_required_setting_raises_config_error_naming_the_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _set_env(monkeypatch, REQUIRED_ENV)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()

    with pytest.raises(ConfigError) as exc_info:
        get_settings()

    assert "GEMINI_API_KEY" in str(exc_info.value)
    get_settings.cache_clear()
