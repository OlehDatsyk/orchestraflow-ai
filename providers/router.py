"""
OrchestraFlow AI - Provider Router & Fallback
================================================
Resolves which AI provider(s) an agent should use, in order, and executes
a structured-output call with automatic retry + fallback across providers.
This is the piece that guarantees "never crash the whole orchestration
because one provider fails."
"""
from __future__ import annotations
import time
from typing import List, Optional, Type, TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import Session

from core.config import settings
from core.models import SettingRow, AiLog
from providers.base import AIProvider, ProviderError, ErrorCategory
from providers.openai_provider import OpenAIProvider
from providers.anthropic_provider import AnthropicProvider
from providers.gemini_provider import GeminiProvider

T = TypeVar("T", bound=BaseModel)

PROVIDER_REGISTRY = {
    "openai": (OpenAIProvider, settings.OPENAI_API_KEY, settings.OPENAI_MODEL),
    "anthropic": (AnthropicProvider, settings.ANTHROPIC_API_KEY, settings.ANTHROPIC_MODEL),
    "gemini": (GeminiProvider, settings.GEMINI_API_KEY, settings.GEMINI_MODEL),
}

# Errors worth retrying on the SAME provider before moving on
RETRYABLE_CATEGORIES = {
    ErrorCategory.TIMEOUT, ErrorCategory.NETWORK,
    ErrorCategory.MALFORMED_OUTPUT, ErrorCategory.RATE_LIMIT,
}


def get_provider_instance(name: str) -> Optional[AIProvider]:
    entry = PROVIDER_REGISTRY.get(name)
    if not entry:
        return None
    cls, key, model = entry
    return cls(api_key=key, model=model)


def default_chain() -> List[str]:
    chain = [settings.PRIMARY_AI_PROVIDER, settings.FALLBACK_AI_PROVIDER, settings.SECONDARY_FALLBACK_AI_PROVIDER]
    out = []
    for p in chain:
        if p in PROVIDER_REGISTRY and p not in out:
            out.append(p)
    for p in PROVIDER_REGISTRY:
        if p not in out:
            out.append(p)
    return out


def get_agent_provider_setting(db: Session, agent_name: str) -> str:
    row = db.query(SettingRow).filter(SettingRow.key == f"provider:{agent_name}").first()
    if row and row.value and row.value != "auto":
        return row.value
    return "auto"


def set_agent_provider_setting(db: Session, agent_name: str, provider: str):
    row = db.query(SettingRow).filter(SettingRow.key == f"provider:{agent_name}").first()
    if not row:
        row = SettingRow(key=f"provider:{agent_name}", value=provider)
        db.add(row)
    else:
        row.value = provider
    db.commit()


def resolve_chain(db: Session, agent_name: str) -> List[str]:
    preferred = get_agent_provider_setting(db, agent_name)
    chain = default_chain()
    if preferred != "auto" and preferred in PROVIDER_REGISTRY:
        chain = [preferred] + [p for p in chain if p != preferred]
    return chain


class AgentCallResult:
    def __init__(self):
        self.success = False
        self.output: Optional[BaseModel] = None
        self.raw_text = ""
        self.provider_used = ""
        self.model_used = ""
        self.fallback_used = False
        self.attempts: List[dict] = []
        self.error_category = ""
        self.error_message = ""


def run_with_fallback(
    db: Session,
    agent_name: str,
    system_prompt: str,
    user_prompt: str,
    schema: Type[T],
    max_tokens: int = 2000,
) -> AgentCallResult:
    chain = resolve_chain(db, agent_name)
    result = AgentCallResult()
    first_provider = chain[0] if chain else None

    for provider_name in chain:
        provider = get_provider_instance(provider_name)
        if provider is None:
            continue

        if not provider.configured:
            result.attempts.append({
                "provider": provider_name, "success": False,
                "error_category": ErrorCategory.MISSING_KEY,
                "error": f"{provider_name} API key not configured.",
            })
            _log_ai(db, provider_name, agent_name, provider.model, 0, False,
                     provider_name != first_provider, ErrorCategory.MISSING_KEY)
            continue

        attempts_for_provider = 1 + max(0, settings.MAX_AGENT_RETRIES)
        for attempt_n in range(attempts_for_provider):
            start = time.time()
            try:
                validated, raw = provider.generate_structured(system_prompt, user_prompt, schema, max_tokens)
                latency = int((time.time() - start) * 1000)
                result.success = True
                result.output = validated
                result.raw_text = raw
                result.provider_used = provider_name
                result.model_used = provider.model
                result.fallback_used = provider_name != first_provider
                result.attempts.append({
                    "provider": provider_name, "success": True, "latency_ms": latency,
                })
                _log_ai(db, provider_name, agent_name, provider.model, latency, True,
                         result.fallback_used, "")
                return result
            except ProviderError as exc:
                latency = int((time.time() - start) * 1000)
                result.attempts.append({
                    "provider": provider_name, "success": False, "latency_ms": latency,
                    "error_category": exc.category, "error": str(exc), "attempt": attempt_n + 1,
                })
                _log_ai(db, provider_name, agent_name, provider.model, latency, False,
                         provider_name != first_provider, exc.category)
                result.error_category = exc.category
                result.error_message = str(exc)
                if exc.category in (ErrorCategory.MISSING_KEY, ErrorCategory.INVALID_KEY, ErrorCategory.QUOTA):
                    break  # no point retrying same provider
                if exc.category not in RETRYABLE_CATEGORIES:
                    break
                # else: loop again (retry same provider) until attempts exhausted
        # move on to next provider in chain

    return result  # success stays False; caller decides how to handle


def _log_ai(db: Session, provider: str, agent_name: str, model: str, latency_ms: int,
            success: bool, fallback_used: bool, error_category: str):
    try:
        db.add(AiLog(
            provider=provider, agent_name=agent_name, model=model,
            latency_ms=latency_ms, success=success,
            fallback_used=fallback_used, error_category=error_category or "",
        ))
        db.commit()
    except Exception:  # noqa: BLE001
        db.rollback()


def provider_status(db: Session) -> List[dict]:
    """Configured/available status for the AI Providers page. Does NOT make
    a network call unless force_check handles that separately."""
    out = []
    for name in PROVIDER_REGISTRY:
        provider = get_provider_instance(name)
        out.append({
            "provider": name,
            "configured": provider.configured,
            "model": provider.model,
        })
    return out
