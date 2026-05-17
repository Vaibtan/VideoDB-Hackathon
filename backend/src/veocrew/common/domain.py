"""Dependency-light domain types shared across workflows and activities.

Kept free of heavy imports (redis, pydantic, vendor SDKs) so the Temporal
workflow sandbox can import them without tripping determinism checks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CampaignInput:
    """The job handed to :class:`CampaignWorkflow`."""

    campaign_id: str
    url: str
    tenant: str = "default"


@dataclass
class CampaignResult:
    """The terminal outcome of a campaign run."""

    campaign_id: str
    status: str
    video_id: str | None = None


@dataclass
class IndexInput:
    """Input to the Indexer activity."""

    campaign_id: str
    url: str
    tenant: str = "default"


@dataclass
class IndexResult:
    """What the Indexer produces: a VideoDB video id + a transcript excerpt."""

    video_id: str
    transcript_excerpt: str


@dataclass
class EmitEvent:
    """Payload for the ``emit_event`` activity (one narrated crew event)."""

    campaign_id: str
    agent: str
    type: str
    payload: dict[str, Any] = field(default_factory=dict)
