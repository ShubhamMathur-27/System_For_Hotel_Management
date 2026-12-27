"""Opens the SQLite database and gives a helper for all-or-nothing saves."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path


def get_connection(db_path) -> sqlite3.Connection:
    """Open the database (use ':memory:' for tests). Foreign keys are switched ON.
    Statements save at once unless they are inside transaction()."""
    if str(db_path) != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection):
    """Save everything inside the 'with' block together, or nothing if an error happens.
    If a transaction is already open, the block simply joins it."""
    if conn.in_transaction:
        yield conn
        return
    conn.execute("BEGIN")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
