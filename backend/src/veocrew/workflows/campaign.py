"""CampaignWorkflow — the durable spine that orchestrates the crew.

This module is imported into Temporal's workflow sandbox, so it imports only
``temporalio`` and the dependency-light domain dataclasses. Activities are
invoked by name; their implementations live in :mod:`veocrew.activities.crew`.
"""

from __future__ import annotations

from datetime import timedelta

from temporalio import workflow

from veocrew.common.domain import (
    CampaignInput,
    CampaignResult,
    EmitEvent,
    IndexInput,
    IndexResult,
)

__all__ = ["CampaignInput", "CampaignResult", "CampaignWorkflow"]

_ACTIVITY_TIMEOUT = timedelta(seconds=30)
# Indexing uploads + indexes a full video server-side — give it real headroom.
_INDEX_TIMEOUT = timedelta(minutes=15)


@workflow.defn
class CampaignWorkflow:
    @workflow.run
    async def run(self, job: CampaignInput) -> CampaignResult:
        await self._emit(job.campaign_id, "scout", "campaign.started")

        indexed: IndexResult = await workflow.execute_activity(
            "index_source",
            IndexInput(campaign_id=job.campaign_id, url=job.url, tenant=job.tenant),
            start_to_close_timeout=_INDEX_TIMEOUT,
            result_type=IndexResult,
        )

        await self._emit(job.campaign_id, "scout", "campaign.completed")
        return CampaignResult(
            campaign_id=job.campaign_id,
            status="completed",
            video_id=indexed.video_id,
        )

    async def _emit(self, campaign_id: str, agent: str, event_type: str) -> None:
        await workflow.execute_activity(
            "emit_event",
            EmitEvent(campaign_id=campaign_id, agent=agent, type=event_type),
            start_to_close_timeout=_ACTIVITY_TIMEOUT,
        )
