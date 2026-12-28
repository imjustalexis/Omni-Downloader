(() => {
  "use strict";

  // Keep aligned with config/settings.py
  const VIDEO_QUALITIES = [
    { value: "best", label: "Best available" },
    { value: "1080p", label: "1080p" },
    { value: "720p", label: "720p" },
    { value: "480p", label: "480p" },
    { value: "360p", label: "360p" },
  ];

  const AUDIO_QUALITIES = [
    { value: "320", label: "320 kbps" },
    { value: "256", label: "256 kbps" },
    { value: "192", label: "192 kbps" },
    { value: "128", label: "128 kbps" },
  ];

  const OUTPUT_FORMATS = {
    video: ["MP4", "MKV", "MOV", "WEBM", "GIF"],
    audio: ["MP3", "WAV", "FLAC", "OGG", "M4A"],
    image: ["PNG", "JPG", "WEBP", "BMP", "ICO"],
  };

  const SUPPORTED_EXTENSIONS = {
    video: new Set([".mp4", ".mkv", ".mov", ".webm", ".gif", ".avi", ".flv", ".wmv", ".m4v", ".mpeg", ".mpg", ".ts"]),
    audio: new Set([".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".wma", ".opus", ".aiff", ".alac"]),
    image: new Set([".png", ".jpg", ".jpeg", ".webp", ".bmp", ".ico", ".tiff", ".tif", ".svg"]),
  };

  // DOM references
  const el = {
    ffmpegBadge: document.getElementById("ffmpeg-badge"),
    ffmpegBadgeText: document.getElementById("ffmpeg-badge-text"),

    tabDownload: document.getElementById("tab-download"),
    tabConvert: document.getElementById("tab-convert"),
    panelDownload: document.getElementById("panel-download"),
    panelConvert: document.getElementById("panel-convert"),

    dlUrl: document.getElementById("dl-url"),
    dlFormat: document.getElementById("dl-format"),
    dlQuality: document.getElementById("dl-quality"),
    dlOutput: document.getElementById("dl-output"),
    dlBrowse: document.getElementById("dl-browse"),
    dlProgressLabel: document.getElementById("dl-progress-label"),
    dlProgressPct: document.getElementById("dl-progress-pct"),
    dlProgressBar: document.getElementById("dl-progress-bar"),
    dlStart: document.getElementById("dl-start"),
    dlStatus: document.getElementById("dl-status"),

    cvSelectFiles: document.getElementById("cv-select-files"),
    cvClearFiles: document.getElementById("cv-clear-files"),
    cvFileInput: document.getElementById("cv-file-input"),
    cvTypeBadge: document.getElementById("cv-type-badge"),
    cvFileList: document.getElementById("cv-file-list"),
    cvFormat: document.getElementById("cv-format"),
    cvOutput: document.getElementById("cv-output"),
    cvBrowse: document.getElementById("cv-browse"),
    cvProgressLabel: document.getElementById("cv-progress-label"),
    cvProgressPct: document.getElementById("cv-progress-pct"),
    cvProgressBar: document.getElementById("cv-progress-bar"),
    cvStart: document.getElementById("cv-start"),
    cvStatus: document.getElementById("cv-status"),
  };

  // UI state
  const state = {
    isDownloading: false,
    isConverting: false,
    selectedFiles: [], // string[] (full paths under pywebview, filenames in browser preview)
    detectedCategory: null,
    canConvert: false,
  };

  function getApi() {
    return window.pywebview && window.pywebview.api ? window.pywebview.api : null;
  }

  // --- Shared UI helpers ---

  function setStatus(targetEl, message, tone = "idle") {
    targetEl.textContent = message;
    targetEl.classList.remove("is-ok", "is-warn", "is-err");
    if (tone === "ok") targetEl.classList.add("is-ok");
    if (tone === "warn") targetEl.classList.add("is-warn");
    if (tone === "err") targetEl.classList.add("is-err");
  }

  function setProgress(labelEl, pctEl, barEl, percent, label) {
    const clamped = Math.max(0, Math.min(100, Number(percent) || 0));
    barEl.style.width = `${clamped}%`;
    barEl.parentElement.setAttribute("aria-valuenow", String(Math.round(clamped)));
    pctEl.textContent = `${Math.round(clamped)}%`;
    if (typeof label === "string") {
      labelEl.textContent = label;
    }
  }

  function setFfmpegBadge(status) {
    el.ffmpegBadge.classList.remove("is-ok", "is-warn", "is-err");
    if (!status) {
      el.ffmpegBadgeText.textContent = "Preview mode";
      return;
    }
    if (status.available) {
      el.ffmpegBadge.classList.add("is-ok");
      el.ffmpegBadgeText.textContent = "FFmpeg ready";
    } else {
      el.ffmpegBadge.classList.add("is-warn");
      el.ffmpegBadgeText.textContent = "FFmpeg missing";
    }
  }

  // --- Tabs ---

  function switchTab(tabName) {
    const isDownload = tabName === "download";
    el.tabDownload.classList.toggle("active", isDownload);
    el.tabDownload.setAttribute("aria-selected", String(isDownload));
    el.panelDownload.hidden = !isDownload;

    el.tabConvert.classList.toggle("active", !isDownload);
    el.tabConvert.setAttribute("aria-selected", String(!isDownload));
    el.panelConvert.hidden = isDownload;
  }

  // --- Download tab ---

  function populateQualityOptions() {
    const fmt = el.dlFormat.value;
    const options = fmt === "MP3" ? AUDIO_QUALITIES : VIDEO_QUALITIES;
    const defaultValue = fmt === "MP3" ? "192" : "best";

    el.dlQuality.innerHTML = "";
    for (const item of options) {
      const opt = document.createElement("option");
      opt.value = item.value;
      opt.textContent = item.label;
      if (item.value === defaultValue) opt.selected = true;
      el.dlQuality.appendChild(opt);
    }
  }

  function validateUrl(raw) {
    const url = (raw || "").trim();
    if (!url) {
      return { valid: false, error: "Enter a URL before starting the download." };
    }
    if (/\s/.test(url)) {
      return { valid: false, error: "The URL contains invalid spaces." };
    }
    try {
      const parsed = new URL(url);
      if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
        return { valid: false, error: "URL must start with http:// or https://." };
      }
      return { valid: true, url };
    } catch {
      return { valid: false, error: "Invalid URL. Enter a full link starting with https://." };
    }
  }

  function setDownloadBusy(busy) {
    state.isDownloading = busy;
    el.dlStart.disabled = busy;
    el.dlStart.textContent = busy ? "Downloading..." : "Download";
    el.dlUrl.disabled = busy;
    el.dlFormat.disabled = busy;
    el.dlQuality.disabled = busy;
    el.dlOutput.disabled = busy;
    el.dlBrowse.disabled = busy;
  }

  function simulateProgress(onTick, onDone) {
    let pct = 0;
    const timer = window.setInterval(() => {
      pct = Math.min(100, pct + 20);
      onTick(pct);
      if (pct >= 100) {
        window.clearInterval(timer);
        onDone();
      }
    }, 220);
  }

  async function handleBrowseOutput(targetInput, statusEl) {
    const api = getApi();
    if (api && typeof api.select_output_dir === "function") {
      try {
        const chosen = await api.select_output_dir(targetInput.value.trim());
        if (chosen) {
          targetInput.value = chosen;
          setStatus(statusEl, "Output folder updated.", "idle");
        }
      } catch (err) {
        setStatus(statusEl, `Failed to open folder picker: ${err}`, "err");
      }
      return;
    }
    setStatus(statusEl, "Folder picker requires the desktop app. You can type a path manually in preview mode.", "warn");
  }

  async function handleStartDownload() {
    if (state.isDownloading) return;

    const urlCheck = validateUrl(el.dlUrl.value);
    if (!urlCheck.valid) {
      setStatus(el.dlStatus, urlCheck.error, "err");
      el.dlUrl.focus();
      return;
    }

    const outputDir = el.dlOutput.value.trim();
    if (!outputDir) {
      setStatus(el.dlStatus, "Select a valid output folder.", "err");
      el.dlOutput.focus();
      return;
    }

    const payload = {
      url: urlCheck.url,
      format: el.dlFormat.value,
      quality: el.dlQuality.value,
      output_dir: outputDir,
    };

    setDownloadBusy(true);
    setProgress(el.dlProgressLabel, el.dlProgressPct, el.dlProgressBar, 0, "Starting...");
    setStatus(el.dlStatus, `Preparing ${payload.format} download...`, "idle");

    const api = getApi();
    if (api && typeof api.start_download === "function") {
      try {
        const res = await api.start_download(payload);
        if (res && res.success === false) {
          setDownloadBusy(false);
          setProgress(el.dlProgressLabel, el.dlProgressPct, el.dlProgressBar, 0, "Ready");
          setStatus(el.dlStatus, res.error || "Could not start download.", "err");
        }
      } catch (err) {
        setDownloadBusy(false);
        setProgress(el.dlProgressLabel, el.dlProgressPct, el.dlProgressBar, 0, "Ready");
        setStatus(el.dlStatus, `Unexpected error: ${err}`, "err");
      }
      return;
    }

    // Browser preview fallback
    simulateProgress(
      (pct) => {
        setProgress(el.dlProgressLabel, el.dlProgressPct, el.dlProgressBar, pct, `Preview: ${pct}%`);
      },
      () => {
        setDownloadBusy(false);
        setStatus(el.dlStatus, `Preview finished (${payload.format} / ${payload.quality}). Connect main.py to download for real.`, "ok");
      }
    );
  }

  // --- Convert tab ---

  function getFileName(path) {
    return String(path).split(/[\\/]/).pop() || String(path);
  }

  function getFileExtension(path) {
    const name = getFileName(path);
    const dotIdx = name.lastIndexOf(".");
    return dotIdx >= 0 ? name.slice(dotIdx).toLowerCase() : "";
  }

  function detectMediaType(path) {
    const ext = getFileExtension(path);
    if (SUPPORTED_EXTENSIONS.video.has(ext)) return "video";
    if (SUPPORTED_EXTENSIONS.audio.has(ext)) return "audio";
    if (SUPPORTED_EXTENSIONS.image.has(ext)) return "image";
    return null;
  }

  function analyzeBatch(files) {
    if (files.length === 0) {
      return { category: null, formats: [], mixed: false, unsupported: [], error: null };
    }

    const categories = new Set();
    const unsupported = [];

    for (const file of files) {
      const cat = detectMediaType(file);
      if (!cat) {
        unsupported.push(getFileName(file));
      } else {
        categories.add(cat);
      }
    }

    if (unsupported.length > 0) {
      return {
        category: null,
        formats: [],
        mixed: false,
        unsupported,
        error: `Unsupported file format: ${unsupported.slice(0, 3).join(", ")}.`,
      };
    }

    if (categories.size > 1) {
      return {
        category: null,
        formats: [],
        mixed: true,
        unsupported: [],
        error: "Mixed media types detected. Select only video, audio, or image files.",
      };
    }

    const category = categories.values().next().value;
    return {
      category,
      formats: OUTPUT_FORMATS[category] || [],
      mixed: false,
      unsupported: [],
      error: null,
    };
  }

  function renderFileList() {
    const files = state.selectedFiles;
    const analysis = analyzeBatch(files);
    state.detectedCategory = analysis.category;
    state.canConvert = Boolean(analysis.category && !analysis.error);

    el.cvClearFiles.disabled = files.length === 0 || state.isConverting;
    el.cvFileList.innerHTML = "";

    // Update detected type badge
    el.cvTypeBadge.classList.remove("is-video", "is-audio", "is-image", "is-error");
    if (files.length === 0) {
      el.cvTypeBadge.textContent = "No files";
      el.cvFileList.innerHTML = '<div class="file-list-empty">Drag &amp; drop media files here or click Select Files</div>';
    } else if (analysis.mixed) {
      el.cvTypeBadge.textContent = "Mixed";
      el.cvTypeBadge.classList.add("is-error");
    } else if (analysis.unsupported.length > 0) {
      el.cvTypeBadge.textContent = "Unsupported";
      el.cvTypeBadge.classList.add("is-error");
    } else {
      el.cvTypeBadge.textContent = `${analysis.category} (${files.length})`;
      el.cvTypeBadge.classList.add(`is-${analysis.category}`);
    }

    // Render list items
    files.forEach((filePath, index) => {
      const name = getFileName(filePath);
      const ext = getFileExtension(filePath).replace(".", "") || "?";
      const isValid = detectMediaType(filePath) !== null;

      const row = document.createElement("div");
      row.className = "file-item";

      const info = document.createElement("div");
      info.className = "file-item-info";

      const badge = document.createElement("span");
      badge.className = isValid ? "file-ext" : "file-ext is-invalid";
      badge.textContent = ext;

      const nameEl = document.createElement("span");
      nameEl.className = "file-name";
      nameEl.title = filePath;
      nameEl.textContent = name;

      info.append(badge, nameEl);

      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "file-remove";
      removeBtn.title = "Remove file";
      removeBtn.textContent = "×";
      removeBtn.disabled = state.isConverting;
      removeBtn.addEventListener("click", () => {
        if (state.isConverting) return;
        state.selectedFiles.splice(index, 1);
        renderFileList();
      });

      row.append(info, removeBtn);
      el.cvFileList.appendChild(row);
    });

    // Populate compatible output formats only
    el.cvFormat.innerHTML = "";
    if (state.canConvert) {
      if (analysis.category === "video") {
        const videoGroup = document.createElement("optgroup");
        videoGroup.label = "Video";
        for (const fmt of OUTPUT_FORMATS.video) {
          const opt = document.createElement("option");
          opt.value = fmt;
          opt.textContent = fmt;
          videoGroup.appendChild(opt);
        }

        const audioGroup = document.createElement("optgroup");
        audioGroup.label = "Audio";
        for (const fmt of OUTPUT_FORMATS.audio) {
          const opt = document.createElement("option");
          opt.value = fmt;
          opt.textContent = fmt;
          audioGroup.appendChild(opt);
        }

        el.cvFormat.append(videoGroup, audioGroup);
      } else {
        for (const fmt of analysis.formats) {
          const opt = document.createElement("option");
          opt.value = fmt;
          opt.textContent = fmt === "ICO" ? "ICO (16–256px)" : fmt;
          el.cvFormat.appendChild(opt);
        }
      }
      el.cvFormat.disabled = state.isConverting;
      el.cvStart.disabled = state.isConverting;
      if (!state.isConverting) {
        setStatus(el.cvStatus, `${files.length} ${analysis.category} file(s) ready. Choose an output format.`, "idle");
      }
    } else {
      const placeholder = document.createElement("option");
      placeholder.value = "";
      placeholder.textContent = files.length === 0 ? "Select files first" : "Incompatible selection";
      el.cvFormat.appendChild(placeholder);
      el.cvFormat.disabled = true;
      el.cvStart.disabled = true;
      if (!state.isConverting) {
        if (analysis.error) {
          setStatus(el.cvStatus, analysis.error, "err");
        } else {
          setStatus(el.cvStatus, "Add files of the same media type to see compatible output formats.", "idle");
        }
      }
    }
  }

  function addFiles(newPaths) {
    if (!Array.isArray(newPaths) || newPaths.length === 0) return;
    const existing = new Set(state.selectedFiles);
    for (const p of newPaths) {
      if (p && !existing.has(p)) {
        state.selectedFiles.push(p);
        existing.add(p);
      }
    }
    setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, 0, "Ready");
    renderFileList();
  }

  function setConvertBusy(busy) {
    state.isConverting = busy;
    el.cvStart.disabled = busy || !state.canConvert;
    el.cvStart.textContent = busy ? "Converting..." : "Convert Batch";
    el.cvSelectFiles.disabled = busy;
    el.cvClearFiles.disabled = busy || state.selectedFiles.length === 0;
    el.cvFormat.disabled = busy || !state.canConvert;
    el.cvOutput.disabled = busy;
    el.cvBrowse.disabled = busy;

    const removeButtons = el.cvFileList.querySelectorAll(".file-remove");
    removeButtons.forEach((btn) => {
      btn.disabled = busy;
    });
  }

  async function handleSelectFiles() {
    if (state.isConverting) return;
    const api = getApi();
    if (api && typeof api.select_files === "function") {
      try {
        const chosen = await api.select_files();
        if (chosen && chosen.length > 0) {
          addFiles(chosen);
        }
      } catch (err) {
        setStatus(el.cvStatus, `Failed to open file picker: ${err}`, "err");
      }
      return;
    }

    // Browser preview fallback using native file input
    el.cvFileInput.value = "";
    el.cvFileInput.click();
  }

  async function handleStartConversion() {
    if (state.isConverting) return;

    if (state.selectedFiles.length === 0) {
      setStatus(el.cvStatus, "Select at least one file to convert.", "err");
      return;
    }

    const analysis = analyzeBatch(state.selectedFiles);
    if (analysis.error || !analysis.category) {
      setStatus(el.cvStatus, analysis.error || "Incompatible file selection.", "err");
      return;
    }

    const outputFormat = el.cvFormat.value;
    if (!outputFormat) {
      setStatus(el.cvStatus, "Choose a compatible output format.", "err");
      return;
    }

    const outputDir = el.cvOutput.value.trim();
    if (!outputDir) {
      setStatus(el.cvStatus, "Select a valid output folder.", "err");
      el.cvOutput.focus();
      return;
    }

    const payload = {
      files: [...state.selectedFiles],
      output_format: outputFormat,
      output_dir: outputDir,
    };

    setConvertBusy(true);
    setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, 0, "Starting...");
    setStatus(el.cvStatus, `Converting ${payload.files.length} file(s) to ${payload.output_format}...`, "idle");

    const api = getApi();
    if (api && typeof api.start_conversion === "function") {
      try {
        const res = await api.start_conversion(payload);
        if (res && res.success === false) {
          setConvertBusy(false);
          setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, 0, "Ready");
          setStatus(el.cvStatus, res.error || "Could not start batch conversion.", "err");
        }
      } catch (err) {
        setConvertBusy(false);
        setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, 0, "Ready");
        setStatus(el.cvStatus, `Unexpected error: ${err}`, "err");
      }
      return;
    }

    // Browser preview fallback
    simulateProgress(
      (pct) => {
        setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, pct, `Preview: ${pct}%`);
      },
      () => {
        setConvertBusy(false);
        setStatus(el.cvStatus, `Preview finished (${payload.files.length} file(s) -> ${payload.output_format}). Connect main.py to convert for real.`, "ok");
      }
    );
  }

  // --- Hooks callable from Python (Fatia 3) ---

  window.omniUI = {
    applyInitialState(data) {
      if (!data) return;
      if (data.default_output_dir) {
        if (!el.dlOutput.value) el.dlOutput.value = data.default_output_dir;
        if (!el.cvOutput.value) el.cvOutput.value = data.default_output_dir;
      }
      if (data.ffmpeg) {
        setFfmpegBadge(data.ffmpeg);
        if (!data.ffmpeg.available) {
          setStatus(el.dlStatus, "FFmpeg not found. Place ffmpeg.exe next to the app or add it to PATH.", "warn");
        }
      }
    },

    onFilesDropped(paths) {
      if (state.isConverting) return;
      if (Array.isArray(paths) && paths.length > 0) {
        addFiles(paths);
      }
    },

    onDownloadProgress(progress) {
      if (!progress) return;
      const meta = [progress.speed, progress.eta ? `ETA ${progress.eta}` : ""].filter(Boolean).join(" • ");
      const label = meta || (progress.status === "processing" ? "Processing..." : "Downloading...");
      setProgress(el.dlProgressLabel, el.dlProgressPct, el.dlProgressBar, progress.percent, label);
      if (progress.message) {
        const tone = progress.status === "error" ? "err" : "idle";
        setStatus(el.dlStatus, progress.message, tone);
      }
    },

    onDownloadDone(result) {
      setDownloadBusy(false);
      if (result && result.success) {
        setProgress(el.dlProgressLabel, el.dlProgressPct, el.dlProgressBar, 100, "Done");
        const name = result.file_path ? getFileName(result.file_path) : "file";
        setStatus(el.dlStatus, `Download complete: ${name}`, "ok");
      } else {
        setProgress(el.dlProgressLabel, el.dlProgressPct, el.dlProgressBar, 0, "Ready");
        setStatus(el.dlStatus, (result && result.error) || "Download failed.", "err");
      }
    },

    onConvertProgress(progress) {
      if (!progress) return;
      const label = progress.total
        ? `${progress.current || 0}/${progress.total}`
        : "Converting...";
      setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, progress.percent, label);
      if (progress.message) {
        const tone = progress.status === "item_error" || progress.status === "error" ? "warn" : "idle";
        setStatus(el.cvStatus, progress.message, tone);
      }
    },

    onConvertDone(result) {
      setConvertBusy(false);
      if (result && result.success) {
        setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, 100, "Done");
        setStatus(el.cvStatus, `Conversion complete: ${result.converted} file(s) converted.`, "ok");
      } else {
        const msg = (result && result.error) || "Batch conversion finished with errors.";
        const tone = result && result.converted > 0 ? "warn" : "err";
        setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, result && result.converted > 0 ? 100 : 0, "Done");
        setStatus(el.cvStatus, msg, tone);
      }
    },
  };

  // --- Event bindings ---

  el.tabDownload.addEventListener("click", () => switchTab("download"));
  el.tabConvert.addEventListener("click", () => switchTab("convert"));

  el.dlFormat.addEventListener("change", populateQualityOptions);
  el.dlBrowse.addEventListener("click", () => handleBrowseOutput(el.dlOutput, el.dlStatus));
  el.dlStart.addEventListener("click", handleStartDownload);
  el.dlUrl.addEventListener("keydown", (e) => {
    if (e.key === "Enter") handleStartDownload();
  });

  el.cvSelectFiles.addEventListener("click", handleSelectFiles);
  el.cvFileInput.addEventListener("change", () => {
    const names = Array.from(el.cvFileInput.files || []).map((f) => f.name);
    addFiles(names);
  });
  el.cvClearFiles.addEventListener("click", () => {
    if (state.isConverting) return;
    state.selectedFiles = [];
    setProgress(el.cvProgressLabel, el.cvProgressPct, el.cvProgressBar, 0, "Ready");
    renderFileList();
  });
  el.cvFileList.addEventListener("dragover", (e) => {
    e.preventDefault();
    if (state.isConverting) return;
    el.cvFileList.classList.add("drag-over");
  });
  el.cvFileList.addEventListener("dragleave", (e) => {
    e.preventDefault();
    if (!el.cvFileList.contains(e.relatedTarget)) {
      el.cvFileList.classList.remove("drag-over");
    }
  });
  el.cvFileList.addEventListener("drop", (e) => {
    e.preventDefault();
    el.cvFileList.classList.remove("drag-over");
    if (state.isConverting) return;

    // On desktop (pywebview), the native Python DOM drop handler supplies full file paths.
    if (getApi()) return;

    const droppedFiles = Array.from((e.dataTransfer && e.dataTransfer.files) || []);
    if (droppedFiles.length === 0) return;

    const names = droppedFiles.map((file) => file.name).filter(Boolean);
    addFiles(names);
  });
  el.cvBrowse.addEventListener("click", () => handleBrowseOutput(el.cvOutput, el.cvStatus));
  el.cvStart.addEventListener("click", handleStartConversion);

  window.addEventListener("pywebviewready", async () => {
    const api = getApi();
    if (api && typeof api.get_initial_state === "function") {
      try {
        const data = await api.get_initial_state();
        window.omniUI.applyInitialState(data);
      } catch (err) {
        setStatus(el.dlStatus, `Failed to load app state: ${err}`, "err");
      }
    }
  });

  // Initial setup
  populateQualityOptions();
  renderFileList();
})();