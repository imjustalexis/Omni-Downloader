"""Omni Downloader desktop entry point and pywebview JS bridge."""

import json
from pathlib import Path
import sys
import threading
from typing import Any
import webbrowser

import webview
from webview.dom import DOMEventHandler

from config.settings import (
    APP_NAME,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_VIDEO_QUALITY,
    SUPPORTED_INPUT_EXTENSIONS,
    get_base_dir,
)
from core.converter import convert_batch
from core.downloader import download_media
from infra.ffmpeg_check import get_ffmpeg_status
from infra.logger import get_logger

logger = get_logger("main")

_WINDOW_BG_COLOR = "#0a0a0a"
_WINDOW_WIDTH = 780
_WINDOW_HEIGHT = 680
_WINDOW_MIN_SIZE = (680, 620)
_REPO_URL = "https://github.com/imjustalexis/omni-downloader/releases/latest"
_PROFILE_URL = "https://github.com/imjustalexis"


def get_ui_entry_path() -> Path:
    """Resolve ui/index.html for both source runs and PyInstaller executables."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        bundled = Path(sys._MEIPASS) / "ui" / "index.html"  # type: ignore[attr-defined]
        if bundled.is_file():
            return bundled.resolve()
    return (get_base_dir() / "ui" / "index.html").resolve()


def _build_file_types() -> tuple[str, ...]:
    """Build native file dialog filters synced with config/settings.py."""
    all_exts = sorted(ext for exts in SUPPORTED_INPUT_EXTENSIONS.values() for ext in exts)
    video_exts = sorted(SUPPORTED_INPUT_EXTENSIONS["video"])
    audio_exts = sorted(SUPPORTED_INPUT_EXTENSIONS["audio"])
    image_exts = sorted(SUPPORTED_INPUT_EXTENSIONS["image"])

    def _fmt(exts: list[str]) -> str:
        return ";".join(f"*{ext}" for ext in exts)

    return (
        f"Supported Media ({_fmt(all_exts)})",
        f"Video ({_fmt(video_exts)})",
        f"Audio ({_fmt(audio_exts)})",
        f"Images ({_fmt(image_exts)})",
        "All files (*.*)",
    )


def _dialog_enum(name: str, legacy_attr: str) -> Any:
    """Support both pywebview 5.x constants and 6.x FileDialog enum."""
    file_dialog = getattr(webview, "FileDialog", None)
    if file_dialog is not None and hasattr(file_dialog, name):
        return getattr(file_dialog, name)
    return getattr(webview, legacy_attr)


class Api:
    """Bridge exposed to ui/app.js via window.pywebview.api."""

    def __init__(self) -> None:
        self._window: webview.Window | None = None
        self._closing = False
        self._lock = threading.Lock()
        self._is_downloading = False
        self._is_converting = False

    def bind_window(self, window: webview.Window) -> None:
        """Attach the active pywebview window to this API instance."""
        self._window = window

    def mark_closing(self) -> None:
        """Prevent background workers from calling evaluate_js after close starts."""
        self._closing = True

    def _emit_js(self, fn_name: str, payload: Any) -> None:
        """Safely invoke a window.omniUI hook using JSON-escaped arguments."""
        if self._closing or self._window is None:
            return
        try:
            encoded = json.dumps(payload)
            self._window.evaluate_js(f"window.omniUI && window.omniUI.{fn_name}({encoded});")
        except Exception:
            # Ignore errors when the window is closing or already destroyed.
            return

    def attach_drag_drop(self) -> None:
        """Bind native pywebview drop handler on document so dropped files keep full Windows paths."""
        if self._window is None:
            return

        def _on_drop(e: dict[str, Any]) -> None:
            if self._is_converting:
                return
            files = (e.get("dataTransfer") or {}).get("files") or []
            paths = [
                str(item.get("pywebviewFullPath") or "")
                for item in files
                if isinstance(item, dict) and item.get("pywebviewFullPath")
            ]
            if paths:
                self._emit_js("onFilesDropped", paths)

        try:
            doc = self._window.dom.document
            doc.events.drop += DOMEventHandler(_on_drop, prevent_default=True, stop_propagation=True)
        except Exception as exc:
            logger.warning("Failed to bind native drag-and-drop handler: %s", exc)

    def get_initial_state(self) -> dict[str, Any]:
        """Return default output path and current FFmpeg availability."""
        return {
            "default_output_dir": str(DEFAULT_OUTPUT_DIR),
            "ffmpeg": get_ffmpeg_status(),
        }

    def open_repo(self) -> None:
        """Open the latest release page in the default system browser."""
        webbrowser.open(_REPO_URL)

    def open_profile(self) -> None:
        """Open the author GitHub profile in the default system browser."""
        webbrowser.open(_PROFILE_URL)

    def select_output_dir(self, current_dir: str = "") -> str | None:
        """Open a native folder picker dialog and return the chosen path."""
        if self._window is None:
            return None

        initial_dir = ""
        if current_dir:
            candidate = Path(current_dir).expanduser()
            if candidate.is_dir():
                initial_dir = str(candidate)
        if not initial_dir and DEFAULT_OUTPUT_DIR.is_dir():
            initial_dir = str(DEFAULT_OUTPUT_DIR)
        if not initial_dir:
            initial_dir = str(Path.home())

        dialog_type = _dialog_enum("FOLDER", "FOLDER_DIALOG")
        result = self._window.create_file_dialog(dialog_type, directory=initial_dir)
        if not result:
            return None
        return str(result[0]) if isinstance(result, (list, tuple)) else str(result)

    def select_files(self) -> list[str] | None:
        """Open a native multi-file picker dialog and return selected paths."""
        if self._window is None:
            return None

        dialog_type = _dialog_enum("OPEN", "OPEN_DIALOG")
        result = self._window.create_file_dialog(
            dialog_type,
            allow_multiple=True,
            file_types=_build_file_types(),
        )
        if not result:
            return None
        if isinstance(result, str):
            return [result]
        return [str(path) for path in result]

    def start_download(self, payload: dict[str, Any] | None) -> dict[str, Any]:
        """Validate request and launch a download in a daemon thread."""
        if not isinstance(payload, dict):
            return {"success": False, "error": "Invalid download request."}

        with self._lock:
            if self._is_downloading:
                return {"success": False, "error": "A download is already in progress."}
            self._is_downloading = True

        url = str(payload.get("url") or "")
        fmt = str(payload.get("format") or "MP4")
        quality = str(payload.get("quality") or DEFAULT_VIDEO_QUALITY)
        output_dir = str(payload.get("output_dir") or DEFAULT_OUTPUT_DIR)

        def _worker() -> None:
            result: dict[str, Any]
            try:
                result = download_media(
                    url=url,
                    output_format=fmt,
                    quality=quality,
                    output_dir=output_dir,
                    progress_callback=lambda p: self._emit_js("onDownloadProgress", p),
                )
            except Exception as exc:
                logger.exception("Unhandled error in download thread: %s", exc)
                result = {
                    "success": False,
                    "file_path": None,
                    "title": None,
                    "format": fmt,
                    "quality": quality,
                    "error": f"Unexpected download error: {exc}",
                }
            finally:
                with self._lock:
                    self._is_downloading = False
            self._emit_js("onDownloadDone", result)

        threading.Thread(target=_worker, daemon=True).start()
        return {"success": True}

    def start_conversion(self, payload: dict[str, Any] | None) -> dict[str, Any]:
        """Validate request and launch a batch conversion in a daemon thread."""
        if not isinstance(payload, dict):
            return {"success": False, "error": "Invalid conversion request."}

        files = payload.get("files")
        if not isinstance(files, list) or not files:
            return {"success": False, "error": "Select at least one file to convert."}

        with self._lock:
            if self._is_converting:
                return {"success": False, "error": "A conversion is already in progress."}
            self._is_converting = True

        output_format = str(payload.get("output_format") or "")
        output_dir = str(payload.get("output_dir") or DEFAULT_OUTPUT_DIR)
        file_paths = [str(item) for item in files]

        def _worker() -> None:
            result: dict[str, Any]
            try:
                result = convert_batch(
                    file_paths=file_paths,
                    output_format=output_format,
                    output_dir=output_dir,
                    progress_callback=lambda p: self._emit_js("onConvertProgress", p),
                )
            except Exception as exc:
                logger.exception("Unhandled error in conversion thread: %s", exc)
                result = {
                    "success": False,
                    "total": len(file_paths),
                    "converted": 0,
                    "failed": len(file_paths),
                    "results": [],
                    "error": f"Unexpected conversion error: {exc}",
                }
            finally:
                with self._lock:
                    self._is_converting = False
            self._emit_js("onConvertDone", result)

        threading.Thread(target=_worker, daemon=True).start()
        return {"success": True}


def main() -> None:
    """Initialize logging, create the desktop window, and start the UI loop."""
    ui_entry = get_ui_entry_path()
    if not ui_entry.is_file():
        logger.error("UI entry file not found: %s", ui_entry)
        raise FileNotFoundError(f"UI entry file not found: {ui_entry}")

    api = Api()
    logger.info("Starting %s (base_dir=%s, ui=%s)", APP_NAME, get_base_dir(), ui_entry)

    window = webview.create_window(
        title=APP_NAME,
        url=ui_entry.as_uri(),
        js_api=api,
        width=_WINDOW_WIDTH,
        height=_WINDOW_HEIGHT,
        min_size=_WINDOW_MIN_SIZE,
        background_color=_WINDOW_BG_COLOR,
    )
    api.bind_window(window)
    window.events.loaded += api.attach_drag_drop
    window.events.closing += api.mark_closing

    webview.start(debug=False)


if __name__ == "__main__":
    main()