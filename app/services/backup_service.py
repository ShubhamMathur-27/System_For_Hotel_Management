"""Make a backup of the database and restore one safely. Admin only (FR-42, BR-13, BR-14)."""
import sqlite3
from pathlib import Path

from app import messages
from app.config import app_config
from app.database.connection import get_connection
from app.database.schema import table_names
from app.errors import BusinessRuleError, NotFoundError
from app.models.report import BackupFile
from app.models.user import User
from app.repositories import backup_repository
from app.rules.permission_rules import AREA_REPORTS, require_area
from app.services import audit_service
from app.utils import clock


def _free_path(folder: Path) -> Path:
    """hotel_YYYYMMDD_HHMMSS.db, or ..._2.db, ..._3.db if that name is already taken."""
    stamp = clock.now().strftime("hotel_%Y%m%d_%H%M%S")
    path = folder / f"{stamp}.db"
    number = 2
    while path.exists():
        path = folder / f"{stamp}_{number}.db"
        number += 1
    return path


def _write_backup(conn: sqlite3.Connection, folder: Path) -> Path:
    """Copy the open database to a new dated file. A half-written file is removed."""
    path = None
    target = None
    try:
        folder.mkdir(parents=True, exist_ok=True)
        path = _free_path(folder)
        target = get_connection(path)
        backup_repository.copy_database(conn, target)
    except (sqlite3.Error, OSError):
        if target is not None:
            target.close()
            target = None
        if path is not None:
            path.unlink(missing_ok=True)
        raise BusinessRuleError(messages.BACKUP_FAILED)
    finally:
        if target is not None:
            target.close()
    return path


def make_backup(conn: sqlite3.Connection, user: User | None, folder: Path | None = None) -> Path:
    """Save a dated copy of the database. Returns the file path."""
    require_area(user, AREA_REPORTS)
    path = _write_backup(conn, folder or app_config.get_backup_folder())
    audit_service.log_action(conn, user.id, user.username, "BACKUP_MADE", f"file {path.name}")
    return path


def list_backups(user: User | None, folder: Path | None = None) -> list[BackupFile]:
    """The .db files in the backup folder, newest name first."""
    require_area(user, AREA_REPORTS)
    folder = folder or app_config.get_backup_folder()
    if not folder.is_dir():
        return []
    files = sorted((f for f in folder.glob("*.db") if f.is_file()), key=lambda f: f.name,
                   reverse=True)
    return [BackupFile(f.name, f.stat().st_size) for f in files]


def _check_backup_file(path: Path, user: User) -> None:
    """Raise BusinessRuleError unless the file is a healthy database of ours with this Admin."""
    if not path.is_file():
        raise NotFoundError(messages.RESTORE_NOT_FOUND)
    source = None
    try:
        source = backup_repository.open_read_only(path)
        if not backup_repository.integrity_is_ok(source):
            raise BusinessRuleError(messages.RESTORE_NOT_DATABASE)
        if not set(table_names()) <= set(backup_repository.list_table_names(source)):
            raise BusinessRuleError(messages.RESTORE_MISSING_TABLES)
        if not backup_repository.has_active_admin(source, user.id, user.username):
            raise BusinessRuleError(messages.RESTORE_NO_ADMIN)
    except sqlite3.DatabaseError:
        raise BusinessRuleError(messages.RESTORE_NOT_DATABASE)
    finally:
        if source is not None:
            source.close()


def restore_backup(conn: sqlite3.Connection, user: User | None, file_name: str,
                   folder: Path | None = None) -> str:
    """Put a backup in place of the current data. The file is checked first; on any problem
    nothing changes. A copy of the current data is saved first. Returns that copy's file name."""
    require_area(user, AREA_REPORTS)
    folder = folder or app_config.get_backup_folder()
    if Path(file_name).name != file_name:
        raise NotFoundError(messages.RESTORE_NOT_FOUND)
    path = folder / file_name
    _check_backup_file(path, user)
    safety_copy = _write_backup(conn, folder)
    source = None
    try:
        source = backup_repository.open_read_only(path)
        backup_repository.copy_database(source, conn)
    except (sqlite3.Error, OSError):
        raise BusinessRuleError(messages.RESTORE_FAILED)
    finally:
        if source is not None:
            source.close()
    audit_service.log_action(conn, user.id, user.username, "BACKUP_RESTORED", f"file {file_name}")
    return safety_copy.name
