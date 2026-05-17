"""Provider-abstracted, tiered LLM client.

``LLMClient`` is the seam the rest of VeoCrew depends on; ``GeminiLLM`` is the
only implementation today. The Gemini SDK is reached through a ``GeminiTransport``
seam so agents and tests depend on behavior, not on the vendor SDK shape.

Tiering (Decision #9): the Strategist/GTM-Analyst use ``PRO``; lighter routing
agents use ``FLASH``. The tier→model table is the single place model ids live.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from veocrew.common.config import Settings, get_settings
from veocrew.common.errors import ProviderRequestError


class ModelTier(StrEnum):
    """Reasoning tier; maps to a concrete Gemini model id."""

    PRO = "pro"
    FLASH = "flash"


# Model ids are no longer hardcoded here — they come from Settings
# (GEMINI_MODEL_PRO / GEMINI_MODEL_FLASH), resolved per-instance below.


@dataclass(frozen=True, slots=True)
class LLMResult:
    """The outcome of one completion call."""

    text: str
    model: str


class _GeminiResponse(Protocol):
    @property
    def text(self) -> str: ...


@dataclass(frozen=True, slots=True)
class _TextResponse:
    """Normalises the vendor response to a guaranteed-``str`` ``text``."""

    text: str


class GeminiTransport(Protocol):
    """Minimal seam over the Gemini SDK's content generation."""

    def generate(self, *, model: str, contents: str, json_mode: bool) -> _GeminiResponse: ...


class LLMClient(Protocol):
    """What VeoCrew agents depend on for reasoning."""

    def complete(self, prompt: str, *, tier: ModelTier, json_mode: bool = False) -> LLMResult: ...

    def complete_json(self, prompt: str, *, tier: ModelTier) -> dict[str, Any]: ...


class _DefaultGeminiTransport:
    def __init__(self, api_key: str) -> None:
        from google import genai

        self._client = genai.Client(api_key=api_key)

    def generate(self, *, model: str, contents: str, json_mode: bool) -> _GeminiResponse:
        from google.genai import types

        config = (
            types.GenerateContentConfig(response_mime_type="application/json")
            if json_mode
            else None
        )
        response = self._client.models.generate_content(
            model=model, contents=contents, config=config
        )
        return _TextResponse(text=response.text or "")


class GeminiLLM(LLMClient):
    """Tiered Gemini-backed implementation of :class:`LLMClient`."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        transport: GeminiTransport | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._transport = transport or _DefaultGeminiTransport(
            self._settings.gemini_api_key.get_secret_value()
        )

    def _model_for(self, tier: ModelTier) -> str:
        models = {
            ModelTier.PRO: self._settings.gemini_model_pro,
            ModelTier.FLASH: self._settings.gemini_model_flash,
        }
        return models[tier]

    def complete(self, prompt: str, *, tier: ModelTier, json_mode: bool = False) -> LLMResult:
        model = self._model_for(tier)
        response = self._transport.generate(model=model, contents=prompt, json_mode=json_mode)
        return LLMResult(text=response.text, model=model)

    def complete_json(self, prompt: str, *, tier: ModelTier) -> dict[str, Any]:
        result = self.complete(prompt, tier=tier, json_mode=True)
        try:
            parsed: dict[str, Any] = json.loads(result.text)
        except json.JSONDecodeError as exc:
            raise ProviderRequestError(
                f"{self._model_for(tier)} returned non-JSON output in JSON mode"
            ) from exc
        return parsed
