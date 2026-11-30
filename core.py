"""Rift Loader - download backend (no GUI)."""
import os
import re
import shutil
import threading
import urllib.parse
import urllib.request

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

APP_NAME = "RiftLoader"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")
DEFAULT_DIR = os.path.join(os.path.expanduser("~"), "Downloads")


class Cancelled(Exception):
    pass


# ---------- FFmpeg ----------
FFMPEG_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP_NAME, "ffmpeg")
FFMPEG_URLS = [
    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
    "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
]


def find_ffmpeg():
    """Return directory containing ffmpeg.exe (local install or PATH), otherwise None."""
    local = os.path.join(FFMPEG_DIR, "ffmpeg.exe")
    if os.path.isfile(local):
        return FFMPEG_DIR
    found = shutil.which("ffmpeg")
    return os.path.dirname(found) if found else None


class FFmpegInstaller:
    """Downloads portable FFmpeg to %LOCALAPPDATA%\\RiftLoader\\ffmpeg (no admin rights required)."""

    def __init__(self, events):
        self.ev = events
        self.cancel = threading.Event()

    def post(self, kind, *data):
        self.ev.put((kind, *data))

    def run(self):
        import zipfile
        import tempfile
        os.makedirs(FFMPEG_DIR, exist_ok=True)
        last_err = None
        for url in FFMPEG_URLS:
            tmp = os.path.join(tempfile.gettempdir(), "riftloader_ffmpeg.zip")
            try:
                self.post("status", "Downloading FFmpeg...")
                self.post("log", f"FFmpeg: {url}")
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=30) as resp, open(tmp, "wb") as f:
                    total = int(resp.headers.get("Content-Length") or 0)
                    done = 0
                    while True:
                        if self.cancel.is_set():
                            raise Cancelled()
                        chunk = resp.read(256 * 1024)
                        if not chunk:
                            break
                        f.write(chunk)
                        done += len(chunk)
                        self.post("progress", done, total)
                self.post("status", "Extracting FFmpeg...")
                got = 0
                with zipfile.ZipFile(tmp) as z:
                    for member in z.namelist():
                        name = os.path.basename(member).lower()
                        if name in ("ffmpeg.exe", "ffprobe.exe"):
                            with z.open(member) as src, open(os.path.join(FFMPEG_DIR, name), "wb") as dst:
                                shutil.copyfileobj(src, dst)
                            got += 1
                if not got:
                    raise RuntimeError("ffmpeg.exe not found in archive")
                self.post("ff_done", FFMPEG_DIR)
                return
            except Cancelled:
                self.post("cancelled")
                return
            except Exception as e:
                last_err = e
                self.post("log", f"⚠ Failed: {e}")
            finally:
                if os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
        self.post("error", f"Failed to install FFmpeg: {last_err}")


def human(n):
    if not n:
        return "?"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def safe_name(name):
    name = re.sub(r'[\\/:*?"<>|]+', "_", name).strip(" .")
    return name or "download"


def unique_path(path):
    base, ext = os.path.splitext(path)
    i = 1
    while os.path.exists(path):
        path = f"{base} ({i}){ext}"
        i += 1
    return path


class Downloader:
    """Runs in a background thread and posts events to the GUI queue."""

    def __init__(self, url, folder, mode, events):
        self.url = url
        self.folder = folder
        self.mode = mode  # "auto" | "video" | "audio" | "file"
        self.ev = events
        self.cancel = threading.Event()

    def post(self, kind, *data):
        self.ev.put((kind, *data))

    # ---------- link type detection ----------
    def probe_direct(self):
        """Return response if the URL points to a direct file, otherwise None."""
        req = urllib.request.Request(self.url, headers={"User-Agent": UA})
        resp = urllib.request.urlopen(req, timeout=20)
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "text/html" in ctype:
            resp.close()
            return None
        return resp

    def run(self):
        try:
            if self.mode == "file":
                resp = self.probe_direct() or urllib.request.urlopen(
                    urllib.request.Request(self.url, headers={"User-Agent": UA}), timeout=20)
                self.download_direct(resp)
            elif self.mode in ("video", "audio"):
                self.download_media()
            else:  # auto
                self.post("status", "Analyzing link...")
                resp = None
                try:
                    resp = self.probe_direct()
                except Exception:
                    resp = None
                if resp is not None:
                    self.download_direct(resp)
                else:
                    self.download_media()
        except Cancelled:
            self.post("cancelled")
        except Exception as e:
            if self.cancel.is_set():
                self.post("cancelled")
                return
            msg = str(e)
            msg = re.sub(r"\x1b\[[0-9;]*m", "", msg)  # strip ANSI colors from yt-dlp
            self.post("error", msg)

    # ---------- direct file ----------
    def download_direct(self, resp):
        total = int(resp.headers.get("Content-Length") or 0)
        name = None
        cd = resp.headers.get("Content-Disposition") or ""
        m = re.search(r"filename\*=UTF-8''([^;]+)", cd, re.I) or \
            re.search(r'filename="?([^";]+)"?', cd, re.I)
        if m:
            name = urllib.parse.unquote(m.group(1))
        if not name:
            name = os.path.basename(urllib.parse.urlparse(resp.geturl()).path)
            name = urllib.parse.unquote(name)
        name = safe_name(name)
        path = unique_path(os.path.join(self.folder, name))
        part = path + ".part"
        self.post("status", f"Downloading: {name}")
        self.post("log", f"File: {name} ({human(total)})")
        done = 0
        try:
            with resp, open(part, "wb") as f:
                while True:
                    if self.cancel.is_set():
                        raise Cancelled()
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    self.post("progress", done, total)
            os.replace(part, path)
        except BaseException:
            if os.path.exists(part):
                os.remove(part)
            raise
        self.post("done", path)

    # ---------- video / audio ----------
    def download_media(self):
        if yt_dlp is None:
            raise RuntimeError("yt-dlp module is not installed: pip install yt-dlp")
        ffmpeg_dir = find_ffmpeg()
        has_ffmpeg = ffmpeg_dir is not None
        result = {"path": None}

        def hook(d):
            if self.cancel.is_set():
                raise Cancelled()
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                self.post("progress", d.get("downloaded_bytes", 0), total)
                speed = d.get("speed")
                eta = d.get("eta")
                extra = []
                if speed:
                    extra.append(f"{human(speed)}/s")
                if eta is not None:
                    extra.append(f"ETA ~{int(eta)}s")
                self.post("substatus", "  •  ".join(extra))
            elif d["status"] == "finished":
                result["path"] = d.get("filename")
                self.post("status", "Processing file...")

        def pp_hook(d):
            if d.get("status") == "finished":
                fp = d.get("info_dict", {}).get("filepath")
                if fp:
                    result["path"] = fp

        class Log:
            def debug(_, m):
                pass

            def warning(_, m):
                self.post("log", "⚠ " + m)

            def error(_, m):
                self.post("log", "✖ " + m)

        opts = {
            "outtmpl": os.path.join(self.folder, "%(title).150B [%(id)s].%(ext)s"),
            "progress_hooks": [hook],
            "postprocessor_hooks": [pp_hook],
            "logger": Log(),
            "noplaylist": True,
            "windowsfilenames": True,
            "quiet": True,
            "no_warnings": False,
        }
        runtimes = {"deno": {}}
        if shutil.which("node"):
            runtimes["node"] = {}
        opts["js_runtimes"] = runtimes
        if ffmpeg_dir:
            opts["ffmpeg_location"] = ffmpeg_dir
        if self.mode == "audio":
            opts["format"] = "bestaudio/best"
            if has_ffmpeg:
                opts["postprocessors"] = [{
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "mp3",
                    "preferredquality": "192",
                }]
        else:
            if has_ffmpeg:
                opts["format"] = "bv*+ba/b"
                opts["merge_output_format"] = "mp4"
            else:
                opts["format"] = "b"  # single pre-merged file
                self.post("log", "FFmpeg not found - downloading best single file (without merging). "
                                 "Click 'INSTALL FFMPEG' for best quality.")

        self.post("status", "Fetching video info...")
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(self.url, download=False)
            title = info.get("title") or "video"
            self.post("log", f"Found: {title}")
            self.post("status", f"Downloading: {title}")
            ydl.process_ie_result(info, download=True)
        self.post("done", result["path"] or self.folder)
