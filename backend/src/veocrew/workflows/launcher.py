"""Seam for starting campaign workflows.

The API depends on the :class:`WorkflowLauncher` protocol, not on the Temporal
client, so it can be driven by a fake in tests. The workflow id is derived
deterministically from the campaign id — the idempotency anchor Slice 4.1
builds on (Temporal rejects a duplicate workflow id).
"""

from __future__ import annotations

from typing import Protocol

from veocrew.common.domain import CampaignInput


class WorkflowLauncher(Protocol):
    async def start_campaign(self, job: CampaignInput) -> None: ...


class TemporalWorkflowLauncher:
    """Starts :class:`CampaignWorkflow` on a Temporal cluster."""

    def __init__(self, *, address: str, namespace: str, task_queue: str) -> None:
        self._address = address
        self._namespace = namespace
        self._task_queue = task_queue

    async def start_campaign(self, job: CampaignInput) -> None:
        from temporalio.client import Client

        from veocrew.workflows.campaign import CampaignWorkflow

        client = await Client.connect(self._address, namespace=self._namespace)
        await client.start_workflow(
            CampaignWorkflow.run,
            job,
            id=f"campaign-{job.campaign_id}",
            task_queue=self._task_queue,
        )
