# Omni Downloader

A minimalist, lightweight Windows desktop utility for downloading web media (`MP4` / `MP3`) and converting local files in batch—available as a standalone `.exe` or directly from source.

Built with a **Python + `pywebview`** backend and a pure **HTML / CSS / JS** dark-mode interface—no Electron bloat, no build step required.

---

## Features (v1.0)

- **Universal Downloader (`yt-dlp`)**
  Download video (`MP4`) or audio (`MP3`) from supported URLs (YouTube, X/Twitter, Instagram, TikTok, etc.) with quality selection, progress tracking, and custom output folders.
- **Local Batch Converter (`ffmpeg` + `Pillow`)**
  Automatically detects file types and displays only compatible output formats:
  - **Video:** `MP4`, `MKV`, `MOV`, `WEBM`, `GIF` *(or convert directly to `MP3`, `WAV`, `FLAC`, `OGG`, `M4A`)*
  - **Audio:** `MP3`, `WAV`, `FLAC`, `OGG`, `M4A`
  - **Image:** `PNG`, `JPG`, `WEBP`, `BMP`, `ICO` *(multi-resolution `16×16` to `256×256` with transparency preserved)*
- **Standalone Windows Executable (`.exe`)**
  Packaged with `PyInstaller` so end users can run it on Windows without installing Python.

---

## Tech Stack

- **Backend:** Python 3.11+, `pywebview`
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (zero Node/bundler overhead)
- **Media Engines:** `yt-dlp`, `ffmpeg`, `Pillow`
- **Packaging:** `PyInstaller` (Windows `.exe`)

---

## Project Structure

```text
omni-downloader/
├── main.py                  # Entry point & pywebview window initialization
├── requirements.txt         # Python dependencies
├── icon.ico                 # Application icon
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

- **For the `.exe` release:**
  - Windows 10/11 (WebView2 Runtime comes pre-installed).
  - **FFmpeg** (`ffmpeg.exe`) placed in the same folder as the `.exe` or available on your system `PATH`.
- **For running / building from source:**
  - **Python 3.11+** + dependencies in `requirements.txt`.

---

## Getting Started

### Option 1: Download Executable (Recommended)
1. Go to the **Releases** page and download the latest release `.zip` (or `OmniDownloader.exe`).
2. Extract the files and make sure `ffmpeg.exe` is in the same folder (or on your `PATH`).
3. Run `OmniDownloader.exe`.

### Option 2: Run from Source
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
- **Audio / Video Separator (`ffmpeg`):** dedicated stream extractor and muted video export
- **Album Cover Fetcher (iTunes Search API):** download official `3000×3000px` album artwork (with `1400×1400px` fallback)
- **Filename Template Presets:** customizable output naming (`Title + quality`, `Title only`, custom template)

### Future
- Download queue / concurrent tasks
- Image post / carousel downloads
- Drag-and-drop file support

---

## License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.