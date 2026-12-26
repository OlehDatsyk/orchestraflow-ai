"""OrchestraFlow AI - Anthropic Claude provider implementation."""
from providers.base import AIProvider, ProviderError, ErrorCategory

# Current Claude models think before they answer, and the thinking counts
# toward max_tokens even though it is not returned. The agents' limits are
# sized for the visible answer, so never send less than this.
MIN_MAX_TOKENS = 16000


class AnthropicProvider(AIProvider):
    name = "anthropic"

    def _call(self, system_prompt: str, user_prompt: str, max_tokens: int) -> str:
        try:
            import anthropic
        except ImportError as exc:
            raise ProviderError(f"anthropic package not installed: {exc}", ErrorCategory.UNKNOWN)

        # Thinking makes long answers slower than the 45 s the other providers get.
        client = anthropic.Anthropic(api_key=self.api_key, timeout=120.0)
        try:
            # "default" fallbacks let the API re-run a request that a safety
            # classifier declines on the model Anthropic recommends for it.
            resp = client.beta.messages.create(
                model=self.model,
                max_tokens=max(max_tokens, MIN_MAX_TOKENS),
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            if resp.stop_reason == "refusal":
                # Not retryable, so the router moves on to the next provider.
                raise ProviderError("Claude declined the request.", ErrorCategory.UNKNOWN)
            # Only text blocks hold the answer; a reply can also carry thinking blocks.
            content = "".join(block.text for block in resp.content if block.type == "text")
            if not content.strip():
                raise ProviderError(
                    f"Claude returned an empty response (stop reason: {resp.stop_reason}).",
                    ErrorCategory.MALFORMED_OUTPUT,
                )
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
