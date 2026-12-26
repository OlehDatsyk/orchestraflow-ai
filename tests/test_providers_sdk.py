"""The OpenAI provider through the real OpenAI SDK.

Only the HTTP transport is replaced, so the SDK builds its own HTTP client
exactly as it does in production. The other tests stub the providers out,
which is why they never noticed when the pinned SDK stopped working.
"""
import importlib
import json

import pytest

from providers.base import ErrorCategory, ProviderError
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
