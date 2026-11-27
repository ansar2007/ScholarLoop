"""Unit tests for environment configuration loading and secret masking."""

from __future__ import annotations

from pathlib import Path

from scholarloop.config import load_settings


def test_load_settings_defaults_without_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("SCHOLARLOOP_MODEL", raising=False)
    monkeypatch.delenv("SCHOLARLOOP_DB_PATH", raising=False)
    monkeypatch.delenv("SCHOLARLOOP_MAX_AGENT_STEPS", raising=False)
    monkeypatch.delenv("SCHOLARLOOP_REQUEST_TIMEOUT", raising=False)

    settings = load_settings(env_file=tmp_path / "missing.env")
    assert settings.gemini_api_key is None
    assert settings.model_name == "gemini-2.5-flash"
    assert settings.db_path == Path("data/scholarloop.db")
    assert settings.max_agent_steps == 6
    assert settings.request_timeout == 15.0


def test_load_settings_reads_env_and_masks_secret(monkeypatch, tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "GEMINI_API_KEY=secret-test-value-123\n"
        "SCHOLARLOOP_MODEL=gemini-2.5-pro\n"
        "SCHOLARLOOP_MAX_AGENT_STEPS=4\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("SCHOLARLOOP_MODEL", raising=False)
    monkeypatch.delenv("SCHOLARLOOP_MAX_AGENT_STEPS", raising=False)

    settings = load_settings(env_file=env_file)
    assert settings.model_name == "gemini-2.5-pro"
    assert settings.max_agent_steps == 4
    assert settings.gemini_api_key is not None
    assert settings.gemini_api_key.get_secret_value() == "secret-test-value-123"
    assert "secret-test-value-123" not in repr(settings)
    assert "secret-test-value-123" not in str(settings)
