"""
OrchestraFlow AI - AI Provider Abstraction
=============================================
Every AI vendor (OpenAI, Anthropic, Gemini) is wrapped behind this common
interface so agents never talk to a vendor SDK directly. This is what
makes provider routing, fallback, and swapping vendors possible without
touching agent code.
"""
from __future__ import annotations
import json
import re
import time
from abc import ABC, abstractmethod
from typing import Type, TypeVar, Tuple

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class ErrorCategory:
    MISSING_KEY = "missing_key"
    INVALID_KEY = "invalid_key"
    RATE_LIMIT = "rate_limit"
    QUOTA = "quota"
    TIMEOUT = "timeout"
    NETWORK = "network"
    MALFORMED_OUTPUT = "malformed_output"
    PROVIDER_OUTAGE = "provider_outage"
    UNKNOWN = "unknown"


class ProviderError(Exception):
    """Raised by a provider implementation. Always carries a normalized
    error_category so the orchestrator can decide whether to retry or
    fall back without inspecting vendor-specific exception types."""

    def __init__(self, message: str, category: str = ErrorCategory.UNKNOWN):
        super().__init__(message)
        self.category = category


class StructuredOutputError(ProviderError):
    def __init__(self, message: str):
        super().__init__(message, ErrorCategory.MALFORMED_OUTPUT)


def _extract_json(text: str) -> dict:
    """Pull a JSON object out of a model response, tolerating markdown
    fences or minor leading/trailing text."""
    text = text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence_match:
        candidate = fence_match.group(1)
    else:
        first = text.find("{")
        last = text.rfind("}")
        candidate = text[first:last + 1] if first != -1 and last != -1 else text
    return json.loads(candidate)


class AIProvider(ABC):
    name: str = "base"

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    # ------------------------------------------------------------------
    @abstractmethod
    def _call(self, system_prompt: str, user_prompt: str, max_tokens: int) -> str:
        """Vendor-specific call. Must raise ProviderError on failure with
        a normalized category. Returns raw text response."""
        raise NotImplementedError

    def generate_text(self, system_prompt: str, user_prompt: str, max_tokens: int = 1500) -> str:
        if not self.configured:
            raise ProviderError(f"{self.name} API key is not configured.", ErrorCategory.MISSING_KEY)
        return self._call(system_prompt, user_prompt, max_tokens)

    def generate_structured(
        self, system_prompt: str, user_prompt: str, schema: Type[T], max_tokens: int = 2000
    ) -> Tuple[T, str]:
        """Ask the model for JSON matching `schema`, then validate it.
        Returns (validated_model_instance, raw_text)."""
        schema_hint = json.dumps(schema.model_json_schema(), indent=2)
        full_system = (
            system_prompt
            + "\n\nYou MUST respond with ONLY a single valid JSON object - no prose, "
              "no markdown fences, no explanation before or after it. The JSON object "
              "must conform to this JSON Schema:\n" + schema_hint
        )
        raw = self.generate_text(full_system, user_prompt, max_tokens=max_tokens)
        try:
            data = _extract_json(raw)
            validated = schema.model_validate(data)
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            raise StructuredOutputError(f"{self.name} returned invalid structured output: {exc}")
        return validated, raw

    def health_check(self) -> dict:
        if not self.configured:
            return {"provider": self.name, "configured": False, "available": False,
                     "latency_ms": 0, "error": "No API key configured."}
        start = time.time()
        try:
            self._call("You are a health check probe.", "Reply with the single word: OK", max_tokens=10)
            latency = int((time.time() - start) * 1000)
            return {"provider": self.name, "configured": True, "available": True,
                     "latency_ms": latency, "error": None}
        except ProviderError as exc:
            latency = int((time.time() - start) * 1000)
            return {"provider": self.name, "configured": True, "available": False,
                     "latency_ms": latency, "error": str(exc), "error_category": exc.category}
        except Exception as exc:  # noqa: BLE001
            latency = int((time.time() - start) * 1000)
            return {"provider": self.name, "configured": True, "available": False,
                     "latency_ms": latency, "error": str(exc), "error_category": ErrorCategory.UNKNOWN}
