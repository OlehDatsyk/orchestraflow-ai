"""Pytest configuration - MUST run before anything imports core.config,
so the test suite always uses an isolated SQLite database and starts with
no AI keys configured (unless a specific test overrides them)."""
import os
import tempfile

TEST_DB = os.path.join(tempfile.gettempdir(), "orchestraflow_test.db")
if os.path.exists(TEST_DB):
    os.remove(TEST_DB)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["OPENAI_API_KEY"] = ""
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""

import pytest  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _init_database():
    from core.database import init_db
    init_db()
    yield
