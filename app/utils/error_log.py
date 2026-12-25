"""Writes unexpected errors to data/logs/app.log so the user never sees Python errors."""
import traceback

from app.config.app_config import PROJECT_ROOT
from app.utils import clock

LOG_FILE = PROJECT_ROOT / "data" / "logs" / "app.log"


def log_error(error: BaseException) -> None:
    """Save the error details to the log file. Never raises."""
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        details = "".join(traceback.format_exception(error))
        with open(LOG_FILE, "a", encoding="utf-8") as log_file:
            log_file.write(f"[{clock.now_text()}]\n{details}\n")
    except OSError:
        pass  # logging must never crash the app
