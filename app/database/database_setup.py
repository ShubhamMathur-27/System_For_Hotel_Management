"""Gets the database ready at start-up: folders, tables and first-run data."""
import sqlite3

from app.config import app_config
from app.database.connection import get_connection
from app.database.schema import create_tables
from app.database.seed.seed_runner import seed_if_needed

DATA_FOLDERS = ["backups", "invoices", "exports", "logs"]


def ensure_data_folders() -> None:
    """Create data/ and its sub folders if they are missing."""
    data_folder = app_config.PROJECT_ROOT / "data"
    data_folder.mkdir(exist_ok=True)
    for name in DATA_FOLDERS:
        (data_folder / name).mkdir(exist_ok=True)


def prepare_database(db_path=None) -> sqlite3.Connection:
    """Open the database, create missing tables, add first-run data. Returns the connection."""
    ensure_data_folders()
    conn = get_connection(db_path or app_config.get_db_path())
    try:
        create_tables(conn)
        seed_if_needed(conn)
    except BaseException:
        conn.close()
        raise
    return conn
