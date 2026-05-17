"""Behavioral spec for the tiered Gemini LLM client."""

from __future__ import annotations

import pytest

from tests.fakes import FakeGeminiTransport
from veocrew.common.config import Settings
from veocrew.common.errors import ProviderRequestError
from veocrew.llm.gemini import GeminiLLM, ModelTier


@pytest.mark.parametrize(
    ("tier", "env_var", "model_id"),
    [
        (ModelTier.PRO, "GEMINI_MODEL_PRO", "gemini-x-pro"),
        (ModelTier.FLASH, "GEMINI_MODEL_FLASH", "gemini-x-flash"),
    ],
)
def test_complete_routes_each_tier_to_its_configured_model(
    monkeypatch: pytest.MonkeyPatch,
    tier: ModelTier,
    env_var: str,
    model_id: str,
) -> None:
    # Model ids are environment config (Decision #9); assert the routing
    # behaviour, not the built-in default constants.
    monkeypatch.setenv("VIDEO_DB_API_KEY", "v")
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv(env_var, model_id)
    transport = FakeGeminiTransport(text="generated answer")
    llm = GeminiLLM(settings=Settings(), transport=transport)

    result = llm.complete("prompt text", tier=tier)

    assert result.text == "generated answer"
    assert result.model == model_id
    assert transport.last_model == model_id
    assert transport.last_contents == "prompt text"


def test_complete_json_parses_structured_output(settings: Settings) -> None:
    transport = FakeGeminiTransport(text='{"summary": "ok", "topics": ["a", "b"]}')
    llm = GeminiLLM(settings=settings, transport=transport)

    data = llm.complete_json("analyse this", tier=ModelTier.PRO)

    assert data == {"summary": "ok", "topics": ["a", "b"]}
    assert transport.last_json is True


def test_complete_json_malformed_output_raises_provider_request_error(
    settings: Settings,
) -> None:
    transport = FakeGeminiTransport(text="not valid json{")
    llm = GeminiLLM(settings=settings, transport=transport)

    with pytest.raises(ProviderRequestError):
        llm.complete_json("analyse this", tier=ModelTier.PRO)


def test_every_tier_routes_to_a_concrete_model(settings: Settings) -> None:
    """Guard: a new ModelTier without a model id must fail loudly here."""
    transport = FakeGeminiTransport(text="x")
    llm = GeminiLLM(settings=settings, transport=transport)

    for tier in ModelTier:
        result = llm.complete("p", tier=tier)
        assert result.model.startswith("gemini-")
