"""Crew activities — the retryable, side-effecting steps Temporal runs.

Activities are grouped on :class:`CrewActivities` so collaborators (the event
bus today; VideoDB/Gemini clients next) are injected once and shared, rather
than reached through globals. Activities are referenced by name from the
workflow, keeping the workflow sandbox free of these heavy imports.
"""

from __future__ import annotations

from temporalio import activity

from veocrew.common.domain import EmitEvent
from veocrew.common.events import CampaignEvent, EventBus


class CrewActivities:
    def __init__(self, *, bus: EventBus) -> None:
        self._bus = bus

    @activity.defn(name="emit_event")
    async def emit_event(self, event: EmitEvent) -> None:
        await self._bus.publish(
            CampaignEvent(
                campaign_id=event.campaign_id,
                agent=event.agent,
                type=event.type,
                payload=event.payload,
            )
        )
