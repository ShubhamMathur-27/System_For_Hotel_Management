from pathlib import Path

from app.config import app_config


def test_get_value_returns_default_when_missing(monkeypatch):
    monkeypatch.delenv("SOME_MISSING_NAME", raising=False)
    assert app_config.get_value("SOME_MISSING_NAME", "fallback") == "fallback"


def test_get_value_returns_default_when_empty(monkeypatch):
    monkeypatch.setenv("SOME_EMPTY_NAME", "   ")
    assert app_config.get_value("SOME_EMPTY_NAME", "fallback") == "fallback"


def test_get_value_returns_real_value(monkeypatch):
    monkeypatch.setenv("SOME_NAME", " hello ")
    assert app_config.get_value("SOME_NAME", "fallback") == "hello"


def test_db_path_default_is_inside_project(monkeypatch):
    monkeypatch.delenv("DB_PATH", raising=False)
    assert app_config.get_db_path() == app_config.PROJECT_ROOT / "data" / "hotel.db"


def test_db_path_works_from_any_folder(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DB_PATH", raising=False)
    assert app_config.get_db_path().is_absolute()


def test_ai_provider_is_lower_case(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "GEMINI")
    assert app_config.get_ai_provider() == "gemini"


def test_ai_key_empty_by_default(monkeypatch):
    monkeypatch.delenv("AI_API_KEY", raising=False)
    assert app_config.get_ai_api_key() == ""


def test_load_config_with_missing_file_does_nothing(tmp_path):
    app_config.load_config(Path(tmp_path) / "no_such.env")
