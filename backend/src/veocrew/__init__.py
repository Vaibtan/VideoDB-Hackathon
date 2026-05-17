"""VeoCrew — autonomous distributed multi-agent GTM content crew on VideoDB.

Package layout:
    common/      configuration, event bus, shared domain types
    videodb_io/  VideoDB SDK wrapper + sandbox manager
    llm/         provider-abstracted (Gemini) tiered LLM client
    activities/  Temporal activities (the concrete agent steps)
    workflows/   Temporal workflows (CampaignWorkflow, SandboxManager)
    agents/      agent-level orchestration glue
    api/         FastAPI surface (REST + SSE + webhook)
"""

__all__ = ["__version__"]

__version__ = "0.1.0"
