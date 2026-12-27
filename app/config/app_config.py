"""Reads settings from the .env file (and the environment). No other file reads .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"

DEFAULT_DB_PATH = "data/hotel.db"
DEFAULT_AI_PROVIDER = "gemini"


def env_file_exists() -> bool:
    """Return True if the .env file is present in the project folder."""
    return ENV_FILE.is_file()


def load_config(env_path: Path = ENV_FILE) -> None:
    """Load values from the .env file into the environment (does nothing if missing)."""
    if env_path.is_file():
        load_dotenv(env_path)


def get_value(name: str, default: str = "") -> str:
    """Return one setting as text. Empty or missing values give the default."""
    value = os.environ.get(name, "").strip()
    return value if value else default


def get_db_path() -> Path:
    """Return the full path of the SQLite database file."""
    relative_or_full = Path(get_value("DB_PATH", DEFAULT_DB_PATH))
    if relative_or_full.is_absolute():
        return relative_or_full
    return PROJECT_ROOT / relative_or_full


def get_ai_provider() -> str:
    """Return the AI provider name in lower case (gemini or groq)."""
    return get_value("AI_PROVIDER", DEFAULT_AI_PROVIDER).lower()


def get_ai_api_key() -> str:
    """Return the AI key, or an empty text if none is set."""
    return get_value("AI_API_KEY")


def get_invoice_folder() -> Path:
    """The folder where invoice text files are saved."""
    return PROJECT_ROOT / "data" / "invoices"


def get_ai_model() -> str:
    """The AI model name from .env (AI_MODEL). Empty means the provider's own default."""
    return get_value("AI_MODEL")


def get_backup_folder() -> Path:
    """The folder where database backups are saved."""
    return PROJECT_ROOT / "data" / "backups"


def get_export_folder() -> Path:
    """The folder where CSV files are saved."""
    return PROJECT_ROOT / "data" / "exports"
