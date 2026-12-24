"""Isolated yt-dlp wrapper for single MP4/MP3 media downloads."""

from pathlib import Path
import tempfile
from typing import Any, Callable
from urllib.parse import urlparse

from config.settings import (
    AUDIO_QUALITY_BITRATES,
    DEFAULT_AUDIO_QUALITY,
    DEFAULT_DOWNLOAD_FORMAT,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_VIDEO_QUALITY,
    DOWNLOAD_FORMATS,
    DOWNLOAD_RETRIES,
    DOWNLOAD_SOCKET_TIMEOUT,
    FFMPEG_BINARY_NAME,
    VIDEO_QUALITY_HEIGHTS,
    get_base_dir,
)
from infra.ffmpeg_check import find_ffmpeg
from infra.logger import get_logger

logger = get_logger("downloader")

ProgressCallback = Callable[[dict[str, Any]], None]


class _YtDlpLogger:
    """Adapter routing yt-dlp internal messages into the app logger."""

    def debug(self, msg: str) -> None:
        return

    def warning(self, msg: str) -> None:
        logger.warning("yt-dlp: %s", msg)

    def error(self, msg: str) -> None:
        logger.error("yt-dlp: %s", msg)


def validate_url(url: str) -> str:
    """Validate and normalize an HTTP(S) media URL."""
    clean_url = (url or "").strip()
    if not clean_url:
        raise ValueError("Informe uma URL antes de iniciar o download.")
    if any(ch.isspace() for ch in clean_url):
        raise ValueError("A URL informada contém espaços inválidos.")

    parsed = urlparse(clean_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("URL inválida. Use um link completo iniciando com http:// ou https://.")
    return clean_url


def _ensure_writable_dir(output_dir: str | Path) -> Path:
    """Create the output directory if needed and verify write access."""
    raw = str(output_dir).strip() if output_dir is not None else ""
    if not raw:
        raise ValueError("Selecione uma pasta de saída válida.")

    target = Path(raw).expanduser().resolve()
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError(f"Não foi possível criar a pasta de saída: {target}") from exc

    if not target.is_dir():
        raise ValueError(f"O destino selecionado não é uma pasta válida: {target}")

    try:
        with tempfile.NamedTemporaryFile(dir=target, prefix=".omni_write_", delete=True):
            pass
    except OSError as exc:
        raise ValueError(f"Sem permissão de escrita na pasta de saída: {target}") from exc

    return target


def _format_speed(bytes_per_sec: float | None) -> str:
    if not bytes_per_sec or bytes_per_sec <= 0:
        return ""
    units = ("B/s", "KB/s", "MB/s", "GB/s")
    value = float(bytes_per_sec)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B/s" else f"{int(value)} {unit}"
        value /= 1024.0
    return ""


def _format_eta(seconds: float | int | None) -> str:
    if seconds is None or seconds < 0:
        return ""
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _emit_progress(callback: ProgressCallback | None, payload: dict[str, Any]) -> None:
    if callback is None:
        return
    try:
        callback(payload)
    except Exception as exc:  # Prevent UI callback errors from aborting the download
        logger.warning("Progress callback error ignored: %s", exc)


def _friendly_download_error(exc: Exception) -> str:
    """Translate common yt-dlp/network errors into user-friendly Portuguese messages."""
    raw = str(exc)
    lowered = raw.lower()

    if any(token in lowered for token in ("timed out", "timeout", "temporary failure", "name or service not known", "getaddrinfo", "connection", "network is unreachable", "failed to resolve")):
        return "Sem conexão com a internet ou tempo de resposta esgotado. Verifique sua rede e tente novamente."
    if "unsupported url" in lowered:
        return "URL não suportada pelo downloader."
    if any(token in lowered for token in ("private video", "video unavailable", "not available", "has been removed", "members-only")):
        return "Mídia indisponível, privada ou removida."
    if "http error 403" in lowered:
        return "Acesso bloqueado pelo servidor (HTTP 403)."
    if "http error 404" in lowered:
        return "Mídia não encontrada no link informado (HTTP 404)."
    if "http error 429" in lowered:
        return "Muitas requisições ao servidor (HTTP 429). Aguarde um pouco e tente novamente."
    if "ffmpeg" in lowered:
        return (
            f"{FFMPEG_BINARY_NAME} é necessário para concluir este download. "
            f"Coloque-o em '{get_base_dir()}' ou no PATH do sistema."
        )
    return "Não foi possível concluir o download. Consulte o log para mais detalhes."


def _build_ydl_options(
    target_dir: Path,
    fmt: str,
    quality: str,
    ffmpeg_path: str | None,
    progress_hook: Callable[[dict[str, Any]], None],
    postprocessor_hook: Callable[[dict[str, Any]], None],
) -> tuple[dict[str, Any], str]:
    """Build yt-dlp options dict and return (options, normalized_quality)."""
    options: dict[str, Any] = {
        "outtmpl": str(target_dir / "%(title).180B.%(ext)s"),
        "noplaylist": True,
        "windowsfilenames": True,
        "quiet": True,
        "no_warnings": True,
        "nocolor": True,
        "socket_timeout": DOWNLOAD_SOCKET_TIMEOUT,
        "retries": DOWNLOAD_RETRIES,
        "logger": _YtDlpLogger(),
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
    }

    if ffmpeg_path:
        options["ffmpeg_location"] = ffmpeg_path

    if fmt == "MP3":
        bitrate = quality if quality in AUDIO_QUALITY_BITRATES else DEFAULT_AUDIO_QUALITY
        options["format"] = "bestaudio/best"
        options["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": AUDIO_QUALITY_BITRATES[bitrate],
            }
        ]
        return options, bitrate

    selected_quality = quality if quality in VIDEO_QUALITY_HEIGHTS else DEFAULT_VIDEO_QUALITY
    max_height = VIDEO_QUALITY_HEIGHTS[selected_quality]

    if ffmpeg_path:
        if max_height is None:
            options["format"] = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/bestvideo+bestaudio/best[ext=mp4]/best"
        else:
            options["format"] = (
                f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/"
                f"bestvideo[height<={max_height}]+bestaudio/"
                f"best[height<={max_height}][ext=mp4]/best[height<={max_height}]/best"
            )
        options["merge_output_format"] = "mp4"
    else:
        logger.warning("FFmpeg not found; falling back to progressive MP4 stream.")
        if max_height is None:
            options["format"] = "best[ext=mp4]/best"
        else:
            options["format"] = f"best[height<={max_height}][ext=mp4]/best[ext=mp4]/best"

    return options, selected_quality


def _resolve_downloaded_file(ydl: Any, info: dict[str, Any] | None, fmt: str, captured_path: str | None) -> str | None:
    """Best-effort resolution of the final downloaded file path."""
    if captured_path and Path(captured_path).is_file():
        return str(Path(captured_path).resolve())

    if not info:
        return None

    requested = info.get("requested_downloads") or []
    for item in requested:
        candidate = item.get("filepath")
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())

    try:
        prepared = Path(ydl.prepare_filename(info))
    except Exception:
        return None

    if prepared.is_file():
        return str(prepared.resolve())

    expected_ext = ".mp3" if fmt == "MP3" else ".mp4"
    with_expected_ext = prepared.with_suffix(expected_ext)
    if with_expected_ext.is_file():
        return str(with_expected_ext.resolve())

    return str(prepared)


def download_media(
    url: str,
    output_format: str = DEFAULT_DOWNLOAD_FORMAT,
    quality: str = DEFAULT_VIDEO_QUALITY,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    progress_callback: ProgressCallback | None = None,
    ffmpeg_path: str | None = None,
) -> dict[str, Any]:
    """Download a single video (MP4) or audio (MP3) using yt-dlp."""
    fmt = (output_format or "").strip().upper()
    if fmt not in DOWNLOAD_FORMATS:
        error_msg = f"Formato inválido: '{output_format}'. Use MP4 ou MP3."
        _emit_progress(progress_callback, {"status": "error", "percent": 0.0, "speed": "", "eta": "", "filename": "", "message": error_msg})
        return {"success": False, "file_path": None, "title": None, "format": fmt, "quality": quality, "error": error_msg}

    try:
        clean_url = validate_url(url)
        target_dir = _ensure_writable_dir(output_dir)
    except ValueError as exc:
        error_msg = str(exc)
        logger.warning("Download validation failed: %s", error_msg)
        _emit_progress(progress_callback, {"status": "error", "percent": 0.0, "speed": "", "eta": "", "filename": "", "message": error_msg})
        return {"success": False, "file_path": None, "title": None, "format": fmt, "quality": quality, "error": error_msg}

    resolved_ffmpeg = ffmpeg_path if ffmpeg_path is not None else find_ffmpeg()
    if fmt == "MP3" and not resolved_ffmpeg:
        error_msg = (
            f"{FFMPEG_BINARY_NAME} é obrigatório para converter downloads em MP3. "
            f"Coloque-o em '{get_base_dir()}' ou adicione ao PATH."
        )
        logger.error("MP3 download aborted: FFmpeg not found.")
        _emit_progress(progress_callback, {"status": "error", "percent": 0.0, "speed": "", "eta": "", "filename": "", "message": error_msg})
        return {"success": False, "file_path": None, "title": None, "format": fmt, "quality": quality, "error": error_msg}

    try:
        import yt_dlp
    except ImportError:
        error_msg = "Biblioteca yt-dlp não instalada. Instale as dependências do requirements.txt."
        logger.error("yt-dlp is not installed.")
        _emit_progress(progress_callback, {"status": "error", "percent": 0.0, "speed": "", "eta": "", "filename": "", "message": error_msg})
        return {"success": False, "file_path": None, "title": None, "format": fmt, "quality": quality, "error": error_msg}

    captured_path: dict[str, str | None] = {"value": None}

    def _progress_hook(data: dict[str, Any]) -> None:
        status = data.get("status")
        filename = Path(data.get("filename") or "").name

        if status == "downloading":
            downloaded = data.get("downloaded_bytes") or 0
            total = data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            percent = min(100.0, (downloaded / total) * 100.0) if total > 0 else 0.0
            _emit_progress(
                progress_callback,
                {
                    "status": "downloading",
                    "percent": round(percent, 1),
                    "speed": _format_speed(data.get("speed")),
                    "eta": _format_eta(data.get("eta")),
                    "filename": filename,
                    "message": f"Baixando... {percent:.1f}%",
                },
            )
        elif status == "finished":
            if data.get("filename"):
                captured_path["value"] = data["filename"]
            _emit_progress(
                progress_callback,
                {
                    "status": "processing",
                    "percent": 100.0,
                    "speed": "",
                    "eta": "",
                    "filename": filename,
                    "message": "Download concluído. Finalizando arquivo...",
                },
            )

    def _postprocessor_hook(data: dict[str, Any]) -> None:
        info_dict = data.get("info_dict") or {}
        filepath = info_dict.get("filepath")
        if data.get("status") == "finished" and filepath:
            captured_path["value"] = filepath
        elif data.get("status") == "started":
            _emit_progress(
                progress_callback,
                {
                    "status": "processing",
                    "percent": 100.0,
                    "speed": "",
                    "eta": "",
                    "filename": Path(filepath or "").name,
                    "message": "Processando mídia com FFmpeg...",
                },
            )

    options, normalized_quality = _build_ydl_options(
        target_dir=target_dir,
        fmt=fmt,
        quality=str(quality).strip(),
        ffmpeg_path=resolved_ffmpeg,
        progress_hook=_progress_hook,
        postprocessor_hook=_postprocessor_hook,
    )

    _emit_progress(
        progress_callback,
        {
            "status": "starting",
            "percent": 0.0,
            "speed": "",
            "eta": "",
            "filename": "",
            "message": "Obtendo informações do link...",
        },
    )
    logger.info("Starting download: format=%s quality=%s url=%s", fmt, normalized_quality, clean_url)

    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            info = ydl.extract_info(clean_url, download=True)
            final_path = _resolve_downloaded_file(ydl, info, fmt, captured_path["value"])
            title = info.get("title") if isinstance(info, dict) else None
    except Exception as exc:
        error_msg = _friendly_download_error(exc)
        logger.error("Download failed for %s: %s", clean_url, exc)
        _emit_progress(
            progress_callback,
            {"status": "error", "percent": 0.0, "speed": "", "eta": "", "filename": "", "message": error_msg},
        )
        return {
            "success": False,
            "file_path": None,
            "title": None,
            "format": fmt,
            "quality": normalized_quality,
            "error": error_msg,
        }

    logger.info("Download finished: %s", final_path)
    _emit_progress(
        progress_callback,
        {
            "status": "finished",
            "percent": 100.0,
            "speed": "",
            "eta": "",
            "filename": Path(final_path).name if final_path else "",
            "message": "Download concluído com sucesso.",
        },
    )
    return {
        "success": True,
        "file_path": final_path,
        "title": title,
        "format": fmt,
        "quality": normalized_quality,
        "error": None,
    }
