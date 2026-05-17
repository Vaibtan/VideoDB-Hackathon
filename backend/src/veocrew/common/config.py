"""Single source of configuration truth.

Loaded once from the process environment (and optionally ``backend/.env``).
Secrets are wrapped in :class:`~pydantic.SecretStr` so they never leak into
logs or tracebacks. The environment-variable contract is declared explicitly
via aliases rather than relying on pydantic's name mangling.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from veocrew.common.errors import ConfigError


class SandboxTier(StrEnum):
    """VideoDB sandbox compute tier (Decision #15)."""

    SMALL = "small"
    MEDIUM = "medium"


class Settings(BaseSettings):
    """Typed application configuration."""

    # No env_file here on purpose: loading .env is a process-bootstrap concern
    # (see veocrew.common.bootstrap), which keeps Settings reading only the
    # real environment and tests fully hermetic.
    model_config = SettingsConfigDict(
        case_sensitive=False,
        extra="ignore",
        populate_by_name=True,
    )

    # Irreducible secrets — no defaults; absence is a hard ConfigError.
    videodb_api_key: SecretStr = Field(validation_alias="VIDEO_DB_API_KEY")
    gemini_api_key: SecretStr = Field(validation_alias="GEMINI_API_KEY")

    # Per-tier Gemini model ids — overridable per environment (Decision #9).
    gemini_model_pro: str = Field(default="gemini-2.5-flash", validation_alias="GEMINI_MODEL_PRO")
    gemini_model_flash: str = Field(
        default="gemini-2.5-flash", validation_alias="GEMINI_MODEL_FLASH"
    )

    # Infra endpoints — default to the local docker-compose values so a
    # secrets-only .env just works; override per environment.
    redis_url: str = Field(default="redis://localhost:6380/0", validation_alias="REDIS_URL")
    temporal_address: str = Field(default="localhost:7233", validation_alias="TEMPORAL_ADDRESS")
    temporal_namespace: str = Field(default="default", validation_alias="TEMPORAL_NAMESPACE")
    temporal_task_queue: str = Field(default="veocrew", validation_alias="TEMPORAL_TASK_QUEUE")
    public_webhook_base: str = Field(
        default="http://localhost:8000", validation_alias="PUBLIC_WEBHOOK_BASE"
    )

    sandbox_default_tier: SandboxTier = Field(
        default=SandboxTier.SMALL,
        validation_alias="VEOCREW_SANDBOX_DEFAULT_TIER",
    )
    sandbox_idle_timeout_seconds: int = Field(
        default=300,
        validation_alias="VEOCREW_SANDBOX_IDLE_TIMEOUT_SECONDS",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, constructed once and cached.

    Translates pydantic's :class:`ValidationError` into a :class:`ConfigError`
    that names the offending environment variables, so a misconfigured
    deployment fails fast with an actionable message instead of a stack trace.
    """
    try:
        return Settings()
    except ValidationError as exc:
        bad_keys = ", ".join(str(loc) for err in exc.errors() for loc in err["loc"])
        raise ConfigError(f"Missing or invalid configuration for: {bad_keys}") from exc
