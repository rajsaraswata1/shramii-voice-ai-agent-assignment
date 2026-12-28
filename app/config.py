"""All settings come from environment variables (optionally a .env file)."""
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

SLOTS = ["09-11", "11-13", "14-16", "16-18"]
MAX_DIAL_ATTEMPTS = 2   # redials when nobody answers
MAX_KEY_ATTEMPTS = 3    # menu repeats when a wrong key is pressed


def llm_model() -> str:
    """'mock' (default) or a LangChain model string such as 'openai:gpt-4o-mini'."""
    return os.getenv("LLM_MODEL", "mock")


def storage() -> str:
    """'memory' (SQLite + mongomock, nothing to install) or 'server' (PostgreSQL + MongoDB)."""
    return os.getenv("STORAGE", "memory")


def postgres_dsn() -> str:
    return os.getenv("POSTGRES_DSN", "postgresql://postgres:postgres@localhost:5432/voice_agent")


def mongo_uri() -> str:
    return os.getenv("MONGO_URI", "mongodb://localhost:27017")


def mongo_db() -> str:
    return os.getenv("MONGO_DB", "voice_agent")


def tomorrow() -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)
