# Omni Downloader

A minimalist, lightweight Windows desktop utility for downloading web media (`MP4` / `MP3`) and converting local files in batch.

Built with a **Python + `pywebview`** backend and a pure **HTML / CSS / JS** dark-mode interface—no Electron bloat, no build step required.

---

## Features (v1.0)

- **Universal Downloader (`yt-dlp`)**
  Download video (`MP4`) or audio (`MP3`) from supported URLs (YouTube, X/Twitter, Instagram, TikTok, etc.) with quality selection, progress tracking, and custom output folders.
- **Local Batch Converter (`ffmpeg` + `Pillow`)**
  Automatically detects file types and displays only compatible output formats:
  - **Video:** `MP4`, `MKV`, `MOV`, `WEBM`, `GIF`
  - **Audio:** `MP3`, `WAV`, `FLAC`, `OGG`, `M4A`
  - **Image:** `PNG`, `JPG`, `WEBP`, `BMP`, `ICO` *(multi-resolution `16×16` to `256×256` with transparency preserved)*

---

## Tech Stack

- **Backend:** Python 3.11+, `pywebview`
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (zero Node/bundler overhead)
- **Media Engines:** `yt-dlp`, `ffmpeg`, `Pillow`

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
│   └── converter.py         # Batch media & image/.ico converter
└── ui/
    ├── index.html           # 2-tab interface layout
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
   git clone https://github.com/imjustalexis/omni-downloader.git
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

## Roadmap

### v1.1
- **Trimmer with Built-in Video Player (`ffmpeg`):** preview local videos and cut segments without re-encoding (`-c copy`)
- **Audio / Video Separator (`ffmpeg`):** extract audio tracks (`MP3` / `WAV`) or save muted videos
- **Album Cover Fetcher (iTunes Search API):** download official `3000×3000px` album artwork (with `1400×1400px` fallback)

### Future
- Standalone Windows executable (`.exe`) via PyInstaller
- Download queue / concurrent tasks
- Drag-and-drop file support

---

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.
