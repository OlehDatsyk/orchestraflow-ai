"""
OrchestraFlow AI - Configuration
=================================
Central place for environment-driven configuration. Nothing sensitive is
ever hard-coded here; API keys are read from the environment only and are
never persisted to the database or logged.
"""
import os
from dotenv import load_dotenv

load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


class Settings:
    APP_NAME = "OrchestraFlow AI"
    APP_VERSION = "1.0.0"

    # --- AI provider keys (never expose these values via the API) ---
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-flash").strip()

    PRIMARY_AI_PROVIDER = os.getenv("PRIMARY_AI_PROVIDER", "openai").strip().lower()
    FALLBACK_AI_PROVIDER = os.getenv("FALLBACK_AI_PROVIDER", "anthropic").strip().lower()
    SECONDARY_FALLBACK_AI_PROVIDER = os.getenv("SECONDARY_FALLBACK_AI_PROVIDER", "gemini").strip().lower()

    # NOTE: a full workflow run executes ~5 agent stages per planning/revision
    # pass (planning, task_breakdown, risk, priority, quality) plus the
    # Project Manager, Documentation, and optional Architect agents. With the
    # default MAX_REVISIONS=2 that is up to 1 + 3*5 + 2 = 18 agent-stage
    # executions in one run, so this default must comfortably exceed that.
    MAX_AGENT_ITERATIONS = _int("MAX_AGENT_ITERATIONS", 25)
    MAX_AGENT_RETRIES = _int("MAX_AGENT_RETRIES", 2)
    MAX_REVISIONS = _int("MAX_REVISIONS", 2)
    MAX_PROJECT_TASKS = _int("MAX_PROJECT_TASKS", 100)
    AGENT_TIMEOUT_SECONDS = _int("AGENT_TIMEOUT_SECONDS", 60)

    DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
    PORT = _int("PORT", 8000)

    @property
    def configured_providers(self):
        out = []
        if self.OPENAI_API_KEY:
            out.append("openai")
        if self.ANTHROPIC_API_KEY:
            out.append("anthropic")
        if self.GEMINI_API_KEY:
            out.append("gemini")
        return out


settings = Settings()
