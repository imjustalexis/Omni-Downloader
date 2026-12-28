"""Application constants, default paths, and supported format mappings."""

from pathlib import Path
import sys

APP_NAME = "Omni Downloader"
APP_VERSION = "1.0.0"


def get_base_dir() -> Path:
    """Return the runtime base directory (next to the .exe when frozen)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


# Default user paths
DEFAULT_OUTPUT_DIR: Path = Path.home() / "Downloads" / APP_NAME
LOG_DIR: Path = get_base_dir() / "logs"
LOG_FILE: Path = LOG_DIR / "omni_downloader.log"

# External binary
FFMPEG_BINARY_NAME = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"

# Downloader configuration
DOWNLOAD_FORMATS: tuple[str, ...] = ("MP4", "MP3")
DEFAULT_DOWNLOAD_FORMAT = "MP4"

VIDEO_QUALITY_HEIGHTS: dict[str, int | None] = {
    "best": None,
    "1080p": 1080,
    "720p": 720,
    "480p": 480,
    "360p": 360,
}
DEFAULT_VIDEO_QUALITY = "best"

AUDIO_QUALITY_BITRATES: dict[str, str] = {
    "320": "320",
    "256": "256",
    "192": "192",
    "128": "128",
}
DEFAULT_AUDIO_QUALITY = "192"

DOWNLOAD_SOCKET_TIMEOUT = 30
DOWNLOAD_RETRIES = 2

# Converter supported formats (v1.0 scope)
OUTPUT_FORMATS: dict[str, tuple[str, ...]] = {
    "video": ("MP4", "MKV", "MOV", "WEBM", "GIF", "MP3", "WAV", "FLAC", "OGG", "M4A"),
    "audio": ("MP3", "WAV", "FLAC", "OGG", "M4A"),
    "image": ("PNG", "JPG", "WEBP", "BMP", "ICO"),
}

OUTPUT_EXTENSION_MAP: dict[str, str] = {
    "MP4": ".mp4",
    "MKV": ".mkv",
    "MOV": ".mov",
    "WEBM": ".webm",
    "GIF": ".gif",
    "MP3": ".mp3",
    "WAV": ".wav",
    "FLAC": ".flac",
    "OGG": ".ogg",
    "M4A": ".m4a",
    "PNG": ".png",
    "JPG": ".jpg",
    "WEBP": ".webp",
    "BMP": ".bmp",
    "ICO": ".ico",
}

SUPPORTED_INPUT_EXTENSIONS: dict[str, frozenset[str]] = {
    "video": frozenset(
        {".mp4", ".mkv", ".mov", ".webm", ".gif", ".avi", ".flv", ".wmv", ".m4v", ".mpeg", ".mpg", ".ts"}
    ),
    "audio": frozenset(
        {".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus", ".aiff", ".alac"}
    ),
    "image": frozenset(
        {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".ico", ".tiff", ".tif", ".svg"}
    ),
}

EXTENSION_TO_CATEGORY: dict[str, str] = {
    ext: category
    for category, extensions in SUPPORTED_INPUT_EXTENSIONS.items()
    for ext in extensions
}

# Image encoding defaults
ICO_SIZES: tuple[tuple[int, int], ...] = (
    (16, 16),
    (24, 24),
    (32, 32),
    (48, 48),
    (64, 64),
    (128, 128),
    (256, 256),
)
DEFAULT_JPEG_QUALITY = 92
DEFAULT_WEBP_QUALITY = 90
