"""Starts the application: database first, then the first screen."""
import sqlite3

from app import messages
from app.config import app_config
from app.database.database_setup import prepare_database
from app.errors import AppError
from app.menus import start_menu
from app.session import Session
from app.utils.error_log import log_error


def _run_app() -> None:
    """Open the database, show the menus, always close the database."""
    conn = prepare_database()
    try:
        start_menu.run(conn, Session())
    finally:
        conn.close()


def run() -> None:
    """Start the app. The user never sees a Python or SQL error."""
    try:
        if not app_config.env_file_exists():
            print(messages.MISSING_ENV)
            return
        app_config.load_config()
        _run_app()
    except (KeyboardInterrupt, EOFError):
        print("\n" + messages.GOODBYE)
    except AppError as error:
        print(error.message)
    except sqlite3.Error as error:
        log_error(error)
        print(messages.DATABASE_PROBLEM)
    except Exception as error:  # last safety net
        log_error(error)
        print(messages.UNEXPECTED_ERROR)
