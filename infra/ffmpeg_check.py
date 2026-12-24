"""Locate ffmpeg.exe in the local app/executable directory or system PATH."""

from pathlib import Path
import shutil
import sys
from typing import Any

from config.settings import FFMPEG_BINARY_NAME, get_base_dir
from infra.logger import get_logger

logger = get_logger("ffmpeg_check")


def _locate_ffmpeg(search_dir: Path | None = None) -> tuple[str | None, str | None, Path]:
    """Return (resolved_path, source, expected_local_dir)."""
    expected_dir = Path(search_dir).resolve() if search_dir is not None else get_base_dir()

    # 1. Next to the executable / project root
    local_candidate = expected_dir / FFMPEG_BINARY_NAME
    if local_candidate.is_file():
        return str(local_candidate.resolve()), "local", expected_dir

    # 2. Bundled inside PyInstaller _MEIPASS directory, if applicable
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bundled_candidate = Path(sys._MEIPASS) / FFMPEG_BINARY_NAME  # type: ignore[attr-defined]
        if bundled_candidate.is_file():
            return str(bundled_candidate.resolve()), "bundled", expected_dir

    # 3. Available in system PATH
    path_candidate = shutil.which(FFMPEG_BINARY_NAME) or shutil.which("ffmpeg")
    if path_candidate:
        return str(Path(path_candidate).resolve()), "path", expected_dir

    return None, None, expected_dir


def find_ffmpeg(search_dir: Path | None = None) -> str | None:
    """Return the resolved path to ffmpeg, or None if unavailable."""
    ffmpeg_path, _, _ = _locate_ffmpeg(search_dir)
    return ffmpeg_path


def is_ffmpeg_available(search_dir: Path | None = None) -> bool:
    """Return True when ffmpeg can be executed from a local folder or PATH."""
    return find_ffmpeg(search_dir) is not None


def get_ffmpeg_status(search_dir: Path | None = None) -> dict[str, Any]:
    """Return structured availability status and a user-facing message."""
    ffmpeg_path, source, expected_dir = _locate_ffmpeg(search_dir)
    if ffmpeg_path:
        logger.info("FFmpeg found (%s): %s", source, ffmpeg_path)
        return {
            "available": True,
            "path": ffmpeg_path,
            "source": source,
            "expected_dir": str(expected_dir),
            "message": f"FFmpeg disponível ({source}).",
        }

    logger.warning(
        "FFmpeg not found in %s or system PATH.",
        expected_dir,
    )
    return {
        "available": False,
        "path": None,
        "source": None,
        "expected_dir": str(expected_dir),
        "message": (
            f"{FFMPEG_BINARY_NAME} não encontrado. Coloque o arquivo na pasta "
            f"'{expected_dir}' ou adicione o FFmpeg ao PATH do sistema."
        ),
    }
