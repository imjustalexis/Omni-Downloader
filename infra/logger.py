"""Simple rotating file and console logger configuration."""

import logging
from logging.handlers import RotatingFileHandler
import sys

from config.settings import LOG_DIR, LOG_FILE

_ROOT_LOGGER_NAME = "omni_downloader"
_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
_MAX_BYTES = 2 * 1024 * 1024  # 2 MB
_BACKUP_COUNT = 2


def _configure_root_logger() -> logging.Logger:
    """Configure the shared application logger once."""
    root = logging.getLogger(_ROOT_LOGGER_NAME)
    if root.handlers:
        return root

    root.setLevel(logging.INFO)
    root.propagate = False
    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    root.addHandler(console_handler)

    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=_MAX_BYTES,
            backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
    except OSError as exc:
        root.warning("Could not initialize file logging at %s: %s", LOG_FILE, exc)

    return root


def get_logger(name: str = _ROOT_LOGGER_NAME) -> logging.Logger:
    """Return a configured logger instance scoped to the application."""
    root = _configure_root_logger()
    if not name or name == _ROOT_LOGGER_NAME:
        return root
    if name.startswith(f"{_ROOT_LOGGER_NAME}."):
        return logging.getLogger(name)
    return logging.getLogger(f"{_ROOT_LOGGER_NAME}.{name}")
