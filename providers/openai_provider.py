"""OrchestraFlow AI - OpenAI provider implementation."""
from providers.base import AIProvider, ProviderError, ErrorCategory


class OpenAIProvider(AIProvider):
    name = "openai"

    def _call(self, system_prompt: str, user_prompt: str, max_tokens: int) -> str:
        try:
            from openai import OpenAI
            from openai import (
                AuthenticationError, RateLimitError, APITimeoutError,
                APIConnectionError, APIStatusError,
            )
        except ImportError as exc:
            raise ProviderError(f"openai package not installed: {exc}", ErrorCategory.UNKNOWN)

        client = OpenAI(api_key=self.api_key, timeout=45.0)
        try:
            resp = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=max_tokens,
                temperature=0.4,
            )
            content = resp.choices[0].message.content or ""
            if not content.strip():
                raise ProviderError("OpenAI returned an empty response.", ErrorCategory.MALFORMED_OUTPUT)
            return content
        except AuthenticationError as exc:
            raise ProviderError(f"OpenAI authentication failed: {exc}", ErrorCategory.INVALID_KEY)
        except RateLimitError as exc:
            msg = str(exc).lower()
            category = ErrorCategory.QUOTA if "quota" in msg else ErrorCategory.RATE_LIMIT
            raise ProviderError(f"OpenAI rate limited/quota: {exc}", category)
        except APITimeoutError as exc:
            raise ProviderError(f"OpenAI timed out: {exc}", ErrorCategory.TIMEOUT)
        except APIConnectionError as exc:
            raise ProviderError(f"OpenAI network error: {exc}", ErrorCategory.NETWORK)
        except APIStatusError as exc:
            status = getattr(exc, "status_code", 0)
            category = ErrorCategory.PROVIDER_OUTAGE if status >= 500 else ErrorCategory.UNKNOWN
            raise ProviderError(f"OpenAI API error ({status}): {exc}", category)
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"OpenAI unexpected error: {exc}", ErrorCategory.UNKNOWN)
