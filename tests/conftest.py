import pytest

from app.db import Store


@pytest.fixture(autouse=True)
def mock_model(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "mock")
    monkeypatch.setenv("LANGSMITH_TRACING", "false")


@pytest.fixture
def db(monkeypatch):
    """In-memory by default. STORAGE=server runs the same tests on PostgreSQL + MongoDB,
    always against separate *_test databases because reset() drops the tables."""
    import os
    if os.getenv("STORAGE") == "server":
        monkeypatch.setenv("POSTGRES_DSN", os.getenv(
            "TEST_POSTGRES_DSN", "postgresql://postgres:postgres@localhost:5432/voice_agent_test"))
        monkeypatch.setenv("MONGO_DB", "voice_agent_test")
    store = Store()
    store.reset()
    return store
