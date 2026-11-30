# NRift Loader

A simple Windows application for downloading videos, audio, and direct files via a link.

## Features

- **Auto link detection**:
  - Video links (YouTube, VK, TikTok, X, Reddit, and more via `yt-dlp`) - downloads video in the best quality (`.mp4`).
  - Direct file links (`.zip`, `.exe`, `.pdf`, images, etc.) - downloads the file directly.
- **Modes**: `AUTO`, `VIDEO`, `AUDIO (MP3)`, `FILE`.
- **Persistent settings**: remembers your save path and selected mode in `%LOCALAPPDATA%\RiftLoader\config.json`.
- **Built-in FFmpeg installer**: click `INSTALL FFMPEG` to download a portable FFmpeg build without admin rights.

## Run from source

Requires Python 3.10+ on Windows:

```bash
pip install -r requirements.txt
python riftloader.py
```

## Build `.exe` and Installer

Building the installer requires [Inno Setup 6](https://jrsoftware.org/isinfo.php).

Run `build.bat` to build both:
- `dist\RiftLoader.exe` - standalone portable executable;
- `dist\RiftLoader-Setup.exe` - Windows installer.
