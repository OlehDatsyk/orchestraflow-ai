"""The OpenAI and Anthropic providers through their real SDKs.

Only the HTTP transport is replaced, so each SDK builds its own HTTP client
exactly as it does in production. The other tests stub the providers out,
which is why they never noticed when the pinned SDKs stopped working.
"""
import importlib
import json

import pytest

from providers.base import ErrorCategory, ProviderError
from providers.anthropic_provider import AnthropicProvider
from providers.openai_provider import OpenAIProvider


@pytest.fixture()
def http(monkeypatch):
    """Answer SDK requests from `replies` ({path: (status, json)}) and record them.

    Newer SDK releases send through httpx2 rather than httpx, so the
    transport of whichever is installed is replaced.
    """
    requests, replies = [], {}

    for name in ("httpx", "httpx2"):
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue

        def handle_request(self, request, _response=module.Response):
            requests.append(request)
            status, body = replies[request.url.path]
            return _response(status, json=body)

        monkeypatch.setattr(module.HTTPTransport, "handle_request", handle_request)
    return requests, replies


def _error(message):
    return {"type": "error", "error": {"type": "authentication_error", "message": message}}


def test_openai_provider_returns_completion(http):
    requests, replies = http
    replies["/v1/chat/completions"] = (200, {
        "id": "chatcmpl-1", "object": "chat.completion", "created": 0, "model": "gpt-4o-mini",
        "choices": [{"index": 0, "finish_reason": "stop",
                     "message": {"role": "assistant", "content": "Plan ready."}}],
    })

    text = OpenAIProvider(api_key="sk-test", model="gpt-4o-mini").generate_text("System", "User", max_tokens=50)

    assert text == "Plan ready."
    body = json.loads(requests[0].content)
    assert body["messages"] == [{"role": "system", "content": "System"}, {"role": "user", "content": "User"}]
    assert body["max_tokens"] == 50


def test_openai_provider_maps_bad_key(http):
    _, replies = http
    replies["/v1/chat/completions"] = (401, _error("Incorrect API key"))

    with pytest.raises(ProviderError) as exc_info:
        OpenAIProvider(api_key="sk-bad", model="gpt-4o-mini").generate_text("System", "User")
    assert exc_info.value.category == ErrorCategory.INVALID_KEY


def _claude_reply(content, stop_reason="end_turn"):
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": content, "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 3, "output_tokens": 2},
    }


def _claude(api_key="sk-ant-test"):
    return AnthropicProvider(api_key=api_key, model="claude-opus-5-6")


def test_anthropic_provider_returns_message(http):
    requests, replies = http
    replies["/v1/messages"] = (200, _claude_reply([{"type": "text", "text": "Plan ready."}]))

    assert _claude().generate_text("System", "User", max_tokens=50) == "Plan ready."

    body = json.loads(requests[0].content)
    assert body["model"] == "claude-opus-5-6"
    assert body["system"] == "System"
    assert body["messages"] == [{"role": "user", "content": "User"}]
    assert body["max_tokens"] == 16000  # room for thinking on top of the 50
    assert body["fallbacks"] == "default"
    assert "temperature" not in body
    assert requests[0].headers["anthropic-beta"] == "server-side-fallback-2026-07-01"


def test_anthropic_provider_skips_thinking_blocks(http):
    _, replies = http
    replies["/v1/messages"] = (200, _claude_reply([
        {"type": "thinking", "thinking": "", "signature": "sig"},
        {"type": "text", "text": "Plan ready."},
    ]))

    assert _claude().generate_text("System", "User") == "Plan ready."


def test_anthropic_provider_reports_refusal(http):
    _, replies = http
    replies["/v1/messages"] = (200, _claude_reply([], stop_reason="refusal"))

    with pytest.raises(ProviderError, match="declined") as exc_info:
        _claude().generate_text("System", "User")
    assert exc_info.value.category == ErrorCategory.UNKNOWN


def test_anthropic_provider_maps_bad_key(http):
    _, replies = http
    replies["/v1/messages"] = (401, _error("invalid x-api-key"))

    with pytest.raises(ProviderError) as exc_info:
        _claude(api_key="sk-ant-bad").generate_text("System", "User")
    assert exc_info.value.category == ErrorCategory.INVALID_KEY
