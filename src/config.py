"""Central configuration loader for TeamFlow."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_MOCK_DB_PATH = DATA_DIR / "mock_db.json"
DEFAULT_TEST_CASES_PATH = DATA_DIR / "test_cases.json"

load_dotenv(BASE_DIR / ".env")

DEFAULT_SQLITE_DB_PATH: Path = Path(
    os.getenv("SQLITE_DB_PATH", str(DATA_DIR / "teamflow.db"))
)


class ConfigError(ValueError):
    """Raised when required environment configuration is missing."""


def get_llm_api_key(required: bool = True) -> str:
    """Return the configured LLM API key from environment variables."""
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if required and not api_key:
        raise ConfigError(
            "Missing GEMINI_API_KEY. Create a .env file in the project root "
            "(see .env.example) and set GEMINI_API_KEY."
        )
    return api_key


MODEL_NAME: str = os.getenv("MODEL_NAME", "gemini-3.5-flash-lite")
REQUEST_TIMEOUT: int = int(os.getenv("REQUEST_TIMEOUT", "45"))
MAX_RETRIES: int = int(os.getenv("MAX_RETRIES", "2"))

GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
GOOGLE_REDIRECT_URI: str = os.getenv("GOOGLE_REDIRECT_URIS", "").split(",")[0].strip()
SECRET_KEY: str = os.getenv("SECRET_KEY", "teamflow-dev-fallback-secret-key").strip()


def is_google_oauth_configured() -> bool:
    """Return True when both Google OAuth client ID and secret are configured."""
    return bool(
        os.getenv("GOOGLE_CLIENT_ID", GOOGLE_CLIENT_ID).strip()
        and os.getenv("GOOGLE_CLIENT_SECRET", GOOGLE_CLIENT_SECRET).strip()
    )

TOKEN_PRICING_PER_1M = {
    "gemini-3.5-flash-lite": {"input": 0.10, "output": 0.40},
    "gemini-3.1-flash-lite": {"input": 0.10, "output": 0.40},
    "gemini-3.8-flash": {"input": 0.15, "output": 0.60},
    "gemini-2.5-flash": {"input": 0.15, "output": 0.60},
    "gemini-2.5-flash-lite": {"input": 0.10, "output": 0.40},
    "gemini-2.0-flash": {"input": 0.10, "output": 0.40},
    "gemini-2.5-pro": {"input": 1.25, "output": 10.00},
}