# Omni Downloader

A minimalist, all-in-one Windows desktop utility for downloading web media, trimming video/audio without re-encoding, separating streams, converting local files in batch, and fetching studio-quality album covers.

Built with a lightweight **Python + `pywebview`** backend and a pure **HTML / CSS / JS** dark-mode interface—no Electron bloat, no build step required.

---

## Features

- **Universal Downloader (`yt-dlp`)**
  Download video (`MP4`) or audio (`MP3`) from supported URLs (YouTube, X/Twitter, Instagram, TikTok, etc.) with quality selection, progress tracking, and custom output folders.
- **Trimmer (`ffmpeg`)**
  Cut local or freshly downloaded MP4/MP3 files by entering start and end timestamps (`MM:SS` or `HH:MM:SS`). Uses stream copy (`-c copy`) whenever possible for instant, lossless cuts.
- **Audio / Video Separator (`ffmpeg`)**
  Extract audio tracks (`MP3` / `WAV`) from any local video or save a muted video file.
- **Local Batch Converter (`ffmpeg` + `Pillow`)**
  Automatically detects file types and displays only compatible output formats:
  - **Video:** `MP4`, `MKV`, `MOV`, `WEBM`, `GIF`
  - **Audio:** `MP3`, `WAV`, `FLAC`, `OGG`, `M4A`
  - **Image:** `PNG`, `JPG`, `WEBP`, `BMP`, `ICO` *(multi-resolution `16×16` to `256×256` with transparency preserved)*
- **Album Cover Fetcher (iTunes Search API)**
  Search by album/artist name or paste a link to download official 1:1 studio artwork at up to `3000×3000px` (with automatic fallback to `1400×1400px`). No API key required.

---

## Tech Stack

- **Backend:** Python 3.11+, `pywebview`
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (zero Node/bundler overhead)
- **Media Engines:** `yt-dlp`, `ffmpeg`, `Pillow`, `requests`

---

## Project Structure

```text
omni-downloader/
├── main.py                  # Entry point & pywebview window initialization
├── requirements.txt         # Python dependencies
├── config/
│   └── settings.py          # Defaults, supported formats & paths
├── infra/
│   ├── ffmpeg_check.py      # Verifies local/system ffmpeg availability
│   └── logger.py            # Simple console/file logging
├── core/
│   ├── downloader.py        # yt-dlp wrapper with progress callbacks
│   ├── processor.py         # ffmpeg trimmer & demuxer
│   ├── converter.py         # Batch media & image/.ico converter
│   └── cover_fetcher.py     # iTunes Search API album cover fetcher
└── ui/
    ├── index.html           # 5-tab interface layout
    ├── style.css            # Minimalist dark theme
    └── app.js               # UI logic & pywebview API bridge
```

---

## Requirements

- **Python 3.11+**
- **FFmpeg** installed and available on your system `PATH` (or placed inside the project directory).
- Windows **WebView2 Runtime** (pre-installed on Windows 10/11).

---

## Getting Started

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/imjustalexis/omni-downloader.git](https://github.com/imjustalexis/omni-downloader.git)
   cd omni-downloader
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the app:**
   ```bash
   python main.py
   ```

---

## Roadmap (Post v1.0)

- Standalone Windows executable (`.exe`) via PyInstaller
- Download queue / concurrent tasks
- Drag-and-drop file support

---

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.
