"""OrchestraFlow AI - Anthropic Claude provider implementation."""
from providers.base import AIProvider, ProviderError, ErrorCategory


class AnthropicProvider(AIProvider):
    name = "anthropic"

    def _call(self, system_prompt: str, user_prompt: str, max_tokens: int) -> str:
        try:
            import anthropic
        except ImportError as exc:
            raise ProviderError(f"anthropic package not installed: {exc}", ErrorCategory.UNKNOWN)

        client = anthropic.Anthropic(api_key=self.api_key, timeout=45.0)
        try:
            resp = client.messages.create(
                model=self.model,
                max_tokens=max_tokens,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
                temperature=0.4,
            )
            content = "".join(block.text for block in resp.content if hasattr(block, "text"))
            if not content.strip():
                raise ProviderError("Claude returned an empty response.", ErrorCategory.MALFORMED_OUTPUT)
            return content
        except anthropic.AuthenticationError as exc:
            raise ProviderError(f"Claude authentication failed: {exc}", ErrorCategory.INVALID_KEY)
        except anthropic.RateLimitError as exc:
            raise ProviderError(f"Claude rate limited: {exc}", ErrorCategory.RATE_LIMIT)
        except anthropic.APITimeoutError as exc:
            raise ProviderError(f"Claude timed out: {exc}", ErrorCategory.TIMEOUT)
        except anthropic.APIConnectionError as exc:
            raise ProviderError(f"Claude network error: {exc}", ErrorCategory.NETWORK)
        except anthropic.PermissionDeniedError as exc:
            raise ProviderError(f"Claude permission/quota error: {exc}", ErrorCategory.QUOTA)
        except anthropic.APIStatusError as exc:
            status = getattr(exc, "status_code", 0)
            category = ErrorCategory.PROVIDER_OUTAGE if status >= 500 else ErrorCategory.UNKNOWN
            raise ProviderError(f"Claude API error ({status}): {exc}", category)
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Claude unexpected error: {exc}", ErrorCategory.UNKNOWN)
