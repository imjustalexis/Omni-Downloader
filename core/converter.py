"""Batch local media converter using FFmpeg (video/audio) and Pillow (image/.ico)."""

from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any, Callable, Sequence

from config.settings import (
    DEFAULT_JPEG_QUALITY,
    DEFAULT_WEBP_QUALITY,
    EXTENSION_TO_CATEGORY,
    FFMPEG_BINARY_NAME,
    ICO_SIZES,
    OUTPUT_EXTENSION_MAP,
    OUTPUT_FORMATS,
    get_base_dir,
)
from infra.ffmpeg_check import find_ffmpeg
from infra.logger import get_logger

logger = get_logger("converter")

ProgressCallback = Callable[[dict[str, Any]], None]

_VIDEO_ARGS: dict[str, list[str]] = {
    "MP4": [
        "-vf",
        "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
    ],
    "MKV": [
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
    ],
    "MOV": [
        "-vf",
        "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
    ],
    "WEBM": [
        "-c:v",
        "libvpx-vp9",
        "-crf",
        "32",
        "-b:v",
        "0",
        "-c:a",
        "libopus",
        "-b:a",
        "128k",
    ],
    "GIF": [
        "-vf",
        "fps=12,scale='min(640,iw)':-1:flags=lanczos,"
        "split[s0][s1];[s0]palettegen=stats_mode=diff[p];"
        "[s1][p]paletteuse=dither=bayer:bayer_scale=5",
        "-loop",
        "0",
        "-an",
    ],
}

_AUDIO_ARGS: dict[str, list[str]] = {
    "MP3": ["-vn", "-c:a", "libmp3lame", "-b:a", "192k"],
    "WAV": ["-vn", "-c:a", "pcm_s16le"],
    "FLAC": ["-vn", "-c:a", "flac"],
    "OGG": ["-vn", "-c:a", "libvorbis", "-q:a", "5"],
    "M4A": ["-vn", "-c:a", "aac", "-b:a", "192k"],
}


def detect_media_type(file_path: str | Path) -> str | None:
    """Return 'video', 'audio', 'image', or None based on file extension."""
    ext = Path(file_path).suffix.lower()
    return EXTENSION_TO_CATEGORY.get(ext)


def get_compatible_formats(file_paths: Sequence[str | Path]) -> dict[str, Any]:
    """Detect batch category and return only compatible output formats."""
    if not file_paths:
        return {
            "category": None,
            "formats": [],
            "mixed": False,
            "unsupported": [],
            "error": "No files selected.",
        }

    categories: set[str] = set()
    unsupported: list[str] = []

    for item in file_paths:
        category = detect_media_type(item)
        if category is None:
            unsupported.append(str(item))
        else:
            categories.add(category)

    if unsupported:
        names = ", ".join(Path(p).name for p in unsupported[:3])
        return {
            "category": None,
            "formats": [],
            "mixed": False,
            "unsupported": unsupported,
            "error": f"Unsupported file format: {names}.",
        }

    if len(categories) > 1:
        return {
            "category": None,
            "formats": [],
            "mixed": True,
            "unsupported": [],
            "error": "Mixed media types detected. Select only video, audio, or image files.",
        }

    category = next(iter(categories))
    return {
        "category": category,
        "formats": list(OUTPUT_FORMATS[category]),
        "mixed": False,
        "unsupported": [],
        "error": None,
    }


def _ensure_writable_dir(output_dir: str | Path) -> Path:
    """Create the output directory if needed and verify write access."""
    raw = str(output_dir).strip() if output_dir is not None else ""
    if not raw:
        raise ValueError("Select a valid output folder.")

    target = Path(raw).expanduser().resolve()
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError(f"Could not create output folder: {target}") from exc

    if not target.is_dir():
        raise ValueError(f"Selected destination is not a valid folder: {target}")

    try:
        with tempfile.NamedTemporaryFile(dir=target, prefix=".omni_write_", delete=True):
            pass
    except OSError as exc:
        raise ValueError(f"No write permission for output folder: {target}") from exc

    return target


def _resolve_output_path(input_path: Path, output_dir: Path, target_format: str) -> Path:
    """Generate a non-colliding output path without overwriting source or existing files."""
    ext = OUTPUT_EXTENSION_MAP[target_format]
    candidate = output_dir / f"{input_path.stem}{ext}"
    resolved_input = input_path.resolve()

    if candidate.resolve() != resolved_input and not candidate.exists():
        return candidate

    candidate = output_dir / f"{input_path.stem}_converted{ext}"
    if candidate.resolve() != resolved_input and not candidate.exists():
        return candidate

    counter = 2
    while True:
        candidate = output_dir / f"{input_path.stem}_converted_{counter}{ext}"
        if candidate.resolve() != resolved_input and not candidate.exists():
            return candidate
        counter += 1


def _emit_progress(callback: ProgressCallback | None, payload: dict[str, Any]) -> None:
    if callback is None:
        return
    try:
        callback(payload)
    except Exception as exc:  # Prevent UI callback errors from aborting the batch
        logger.warning("Progress callback error ignored: %s", exc)


def _has_transparency(img: Any) -> bool:
    """Return True if a Pillow image carries alpha or palette transparency."""
    return img.mode in ("RGBA", "LA", "PA") or (img.mode == "P" and "transparency" in img.info)


def _load_svg_as_image(input_path: Path) -> Any:
    """Render an SVG file to an in-memory RGBA Pillow Image via resvg-py."""
    from io import BytesIO
    from PIL import Image

    try:
        import resvg_py
    except ImportError as exc:
        raise RuntimeError(
            "resvg-py is not installed. Install dependencies from requirements.txt to convert SVG files."
        ) from exc

    try:
        png_bytes = resvg_py.svg_to_bytes(svg_path=str(input_path))
    except Exception as exc:
        raise RuntimeError(f"Failed to render SVG '{input_path.name}': {exc}") from exc

    if not png_bytes:
        raise RuntimeError(f"Failed to render SVG '{input_path.name}': empty image output.")

    with Image.open(BytesIO(png_bytes)) as rendered:
        return rendered.convert("RGBA")


def _save_pillow_image(img: Any, output_path: Path, fmt: str) -> None:
    """Encode and save a Pillow image in the requested target format."""
    from PIL import Image

    if fmt == "ICO":
        rgba = img.convert("RGBA")
        side = max(rgba.width, rgba.height)
        canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        offset = ((side - rgba.width) // 2, (side - rgba.height) // 2)
        # Copy RGBA pixels directly so semi-transparent alpha is not squared.
        canvas.paste(rgba, offset)

        # Upscale sources smaller than 256x256 so all requested sizes are embedded.
        max_ico_size = max(w for w, _ in ICO_SIZES)
        if side < max_ico_size:
            canvas = canvas.resize((max_ico_size, max_ico_size), Image.Resampling.LANCZOS)

        canvas.save(output_path, format="ICO", sizes=list(ICO_SIZES))
        return

    if fmt == "JPG":
        if _has_transparency(img):
            rgba = img.convert("RGBA")
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel("A"))
            rgb = background
        else:
            rgb = img.convert("RGB")
        rgb.save(output_path, format="JPEG", quality=DEFAULT_JPEG_QUALITY, optimize=True)
        return

    if fmt == "BMP":
        if _has_transparency(img):
            rgba = img.convert("RGBA")
            background = Image.new("RGB", rgba.size, (255, 255, 255))
            background.paste(rgba, mask=rgba.getchannel("A"))
            rgb = background
        else:
            rgb = img.convert("RGB")
        rgb.save(output_path, format="BMP")
        return

    if fmt == "PNG":
        out_img = img.convert("RGBA") if _has_transparency(img) else img.convert("RGB")
        out_img.save(output_path, format="PNG")
        return

    if fmt == "WEBP":
        out_img = img.convert("RGBA") if _has_transparency(img) else img.convert("RGB")
        out_img.save(output_path, format="WEBP", quality=DEFAULT_WEBP_QUALITY)
        return

    raise ValueError(f"Unsupported image format: {fmt}")


def convert_image(input_path: Path, output_path: Path, target_format: str) -> None:
    """Convert an image with Pillow (rendering SVG inputs via resvg-py first)."""
    from PIL import Image, ImageOps

    fmt = target_format.upper()
    if input_path.suffix.lower() == ".svg":
        with _load_svg_as_image(input_path) as img:
            _save_pillow_image(img, output_path, fmt)
        return

    with Image.open(input_path) as raw_img:
        img = ImageOps.exif_transpose(raw_img)
        _save_pillow_image(img, output_path, fmt)


def _convert_with_ffmpeg(
    input_path: Path,
    output_path: Path,
    category: str,
    target_format: str,
    ffmpeg_path: str,
) -> None:
    """Convert a video or audio file via FFmpeg subprocess."""
    is_audio_output = target_format in _AUDIO_ARGS
    codec_args = _AUDIO_ARGS[target_format] if is_audio_output else _VIDEO_ARGS[target_format]
    cmd = [
        ffmpeg_path,
        "-nostdin",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(input_path),
        *codec_args,
        str(output_path),
    ]

    creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creationflags,
        check=False,
    )
    if result.returncode != 0:
        if output_path.exists():
            output_path.unlink(missing_ok=True)
        stderr_detail = (result.stderr or "").strip() or f"FFmpeg exited with code {result.returncode}"
        lowered = stderr_detail.lower()
        if category == "video" and is_audio_output and any(
            token in lowered for token in ("does not contain any stream", "matches no streams", "no audio")
        ):
            raise RuntimeError("This video does not contain an audio track.")
        raise RuntimeError(stderr_detail)


def convert_file(
    input_path: str | Path,
    output_format: str,
    output_dir: str | Path,
    ffmpeg_path: str | None = None,
) -> dict[str, Any]:
    """Convert a single local file into the requested compatible format."""
    batch_result = convert_batch(
        file_paths=[input_path],
        output_format=output_format,
        output_dir=output_dir,
        ffmpeg_path=ffmpeg_path,
    )
    if batch_result["results"]:
        return batch_result["results"][0]
    return {
        "input": str(input_path),
        "output": None,
        "category": None,
        "success": False,
        "error": batch_result["error"],
    }


def convert_batch(
    file_paths: Sequence[str | Path],
    output_format: str,
    output_dir: str | Path,
    progress_callback: ProgressCallback | None = None,
    ffmpeg_path: str | None = None,
) -> dict[str, Any]:
    """Convert a homogeneous batch of local media files into output_format."""
    paths = [Path(p) for p in file_paths if str(p).strip()]
    total = len(paths)
    fmt = (output_format or "").strip().upper().lstrip(".")

    compatibility = get_compatible_formats(paths)
    if compatibility["error"]:
        error_msg = compatibility["error"]
        logger.warning("Batch conversion rejected: %s", error_msg)
        _emit_progress(progress_callback, {"current": 0, "total": total, "percent": 0.0, "filename": "", "status": "error", "message": error_msg})
        return {"success": False, "total": total, "converted": 0, "failed": total, "results": [], "error": error_msg}

    category = compatibility["category"]
    allowed_formats = compatibility["formats"]
    if fmt not in allowed_formats:
        allowed_str = ", ".join(allowed_formats)
        error_msg = f"Output format '{fmt}' is incompatible with {category}. Valid options: {allowed_str}."
        logger.warning("Batch conversion rejected: %s", error_msg)
        _emit_progress(progress_callback, {"current": 0, "total": total, "percent": 0.0, "filename": "", "status": "error", "message": error_msg})
        return {"success": False, "total": total, "converted": 0, "failed": total, "results": [], "error": error_msg}

    try:
        target_dir = _ensure_writable_dir(output_dir)
    except ValueError as exc:
        error_msg = str(exc)
        logger.warning("Batch output dir error: %s", error_msg)
        _emit_progress(progress_callback, {"current": 0, "total": total, "percent": 0.0, "filename": "", "status": "error", "message": error_msg})
        return {"success": False, "total": total, "converted": 0, "failed": total, "results": [], "error": error_msg}

    resolved_ffmpeg: str | None = None
    if category in ("video", "audio"):
        resolved_ffmpeg = ffmpeg_path if ffmpeg_path is not None else find_ffmpeg()
        if not resolved_ffmpeg:
            error_msg = (
                f"{FFMPEG_BINARY_NAME} not found. Place the file in "
                f"'{get_base_dir()}' or add it to PATH to convert {category}."
            )
            logger.error("Batch conversion aborted: FFmpeg not found.")
            _emit_progress(progress_callback, {"current": 0, "total": total, "percent": 0.0, "filename": "", "status": "error", "message": error_msg})
            return {"success": False, "total": total, "converted": 0, "failed": total, "results": [], "error": error_msg}
    else:
        try:
            import PIL  # noqa: F401
        except ImportError:
            error_msg = "Pillow is not installed. Install dependencies from requirements.txt."
            logger.error("Pillow is not installed.")
            _emit_progress(progress_callback, {"current": 0, "total": total, "percent": 0.0, "filename": "", "status": "error", "message": error_msg})
            return {"success": False, "total": total, "converted": 0, "failed": total, "results": [], "error": error_msg}

    results: list[dict[str, Any]] = []
    converted = 0
    failed = 0

    for idx, src in enumerate(paths, start=1):
        base_pct = round(((idx - 1) / total) * 100.0, 1)
        _emit_progress(
            progress_callback,
            {
                "current": idx,
                "total": total,
                "percent": base_pct,
                "filename": src.name,
                "status": "converting",
                "message": f"Converting ({idx}/{total}): {src.name}",
            },
        )

        if not src.is_file():
            error_msg = f"File not found or moved: {src}"
            logger.warning(error_msg)
            failed += 1
            results.append({"input": str(src), "output": None, "category": category, "success": False, "error": error_msg})
            _emit_progress(
                progress_callback,
                {
                    "current": idx,
                    "total": total,
                    "percent": round((idx / total) * 100.0, 1),
                    "filename": src.name,
                    "status": "item_error",
                    "message": error_msg,
                },
            )
            continue

        output_path = _resolve_output_path(src, target_dir, fmt)
        try:
            if category == "image":
                convert_image(src, output_path, fmt)
            else:
                assert resolved_ffmpeg is not None
                _convert_with_ffmpeg(src, output_path, category, fmt, resolved_ffmpeg)

            converted += 1
            logger.info("Converted (%s -> %s): %s -> %s", category, fmt, src, output_path)
            results.append({"input": str(src), "output": str(output_path), "category": category, "success": True, "error": None})
            _emit_progress(
                progress_callback,
                {
                    "current": idx,
                    "total": total,
                    "percent": round((idx / total) * 100.0, 1),
                    "filename": src.name,
                    "status": "item_done",
                    "message": f"Done ({idx}/{total}): {output_path.name}",
                },
            )
        except Exception as exc:
            if output_path.exists():
                output_path.unlink(missing_ok=True)
            error_msg = f"Failed to convert {src.name}: {exc}"
            logger.error("Conversion error for %s: %s", src, exc)
            failed += 1
            results.append({"input": str(src), "output": None, "category": category, "success": False, "error": error_msg})
            _emit_progress(
                progress_callback,
                {
                    "current": idx,
                    "total": total,
                    "percent": round((idx / total) * 100.0, 1),
                    "filename": src.name,
                    "status": "item_error",
                    "message": error_msg,
                },
            )

    summary_msg = f"Conversion finished: {converted} completed, {failed} failed."
    _emit_progress(
        progress_callback,
        {
            "current": total,
            "total": total,
            "percent": 100.0,
            "filename": "",
            "status": "finished",
            "message": summary_msg,
        },
    )
    return {
        "success": failed == 0,
        "total": total,
        "converted": converted,
        "failed": failed,
        "results": results,
        "error": None if failed == 0 else summary_msg,
    }
