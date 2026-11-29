"""Environment-driven configuration for ScholarLoop."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, SecretStr


class Settings(BaseModel):
    """Runtime settings loaded from environment variables and optional .env."""

    gemini_api_key: SecretStr | None = Field(default=None)
    model_name: str = Field(default="gemini-3.8-flash", min_length=1)
    db_path: Path = Field(default=Path("data/scholarloop.db"))
    max_agent_steps: int = Field(default=6, ge=1, le=20)
    request_timeout: float = Field(default=15.0, gt=0.0, le=120.0)


def load_settings(env_file: str | Path | None = ".env") -> Settings:
    """Load settings from `.env` (if present) and process environment variables."""
    if env_file is not None:
        env_path = Path(env_file)
        if env_path.is_file():
            load_dotenv(dotenv_path=env_path, override=False)

    raw_key = os.getenv("GEMINI_API_KEY", "").strip()
    api_key = SecretStr(raw_key) if raw_key else None

    model_name = os.getenv("SCHOLARLOOP_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    db_path = Path(os.getenv("SCHOLARLOOP_DB_PATH", "data/scholarloop.db").strip() or "data/scholarloop.db")
    max_steps = int(os.getenv("SCHOLARLOOP_MAX_AGENT_STEPS", "6"))
    timeout = float(os.getenv("SCHOLARLOOP_REQUEST_TIMEOUT", "15"))

    return Settings(
        gemini_api_key=api_key,
        model_name=model_name,
        db_path=db_path,
        max_agent_steps=max_steps,
        request_timeout=timeout,
    )
