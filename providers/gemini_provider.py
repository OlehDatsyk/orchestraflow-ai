"""OrchestraFlow AI - Google Gemini provider implementation."""
from providers.base import AIProvider, ProviderError, ErrorCategory


class GeminiProvider(AIProvider):
    name = "gemini"

    def _call(self, system_prompt: str, user_prompt: str, max_tokens: int) -> str:
        try:
            import google.generativeai as genai
            from google.api_core import exceptions as g_exceptions
        except ImportError as exc:
            raise ProviderError(f"google-generativeai package not installed: {exc}", ErrorCategory.UNKNOWN)

        try:
            genai.configure(api_key=self.api_key)
            model = genai.GenerativeModel(model_name=self.model, system_instruction=system_prompt)
            resp = model.generate_content(
                user_prompt,
                generation_config=genai.types.GenerationConfig(
                    max_output_tokens=max_tokens, temperature=0.4,
                ),
                request_options={"timeout": 45},
            )
            text = getattr(resp, "text", None)
            if not text or not text.strip():
                raise ProviderError("Gemini returned an empty response.", ErrorCategory.MALFORMED_OUTPUT)
            return text
        except g_exceptions.Unauthenticated as exc:
            raise ProviderError(f"Gemini authentication failed: {exc}", ErrorCategory.INVALID_KEY)
        except g_exceptions.PermissionDenied as exc:
            raise ProviderError(f"Gemini permission denied: {exc}", ErrorCategory.INVALID_KEY)
        except g_exceptions.ResourceExhausted as exc:
            raise ProviderError(f"Gemini quota/rate limit: {exc}", ErrorCategory.QUOTA)
        except g_exceptions.DeadlineExceeded as exc:
            raise ProviderError(f"Gemini timed out: {exc}", ErrorCategory.TIMEOUT)
        except g_exceptions.ServiceUnavailable as exc:
            raise ProviderError(f"Gemini service unavailable: {exc}", ErrorCategory.PROVIDER_OUTAGE)
        except g_exceptions.GoogleAPICallError as exc:
            raise ProviderError(f"Gemini API error: {exc}", ErrorCategory.NETWORK)
        except ProviderError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise ProviderError(f"Gemini unexpected error: {exc}", ErrorCategory.UNKNOWN)
