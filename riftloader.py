"""
Rift Loader - paste a link, get a file.
 * Video link (YouTube, VK, TikTok, X, etc.) -> video (via yt-dlp)
 * Direct file link -> downloads file as-is
"""
import os
import re
import sys
import json
import queue
import threading
import ctypes
import tkinter as tk
from tkinter import filedialog, messagebox

from core import APP_NAME, DEFAULT_DIR, Downloader, FFmpegInstaller, find_ffmpeg, human

# ---------- Windows environment: DPI awareness + custom taskbar icon ----------
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
try:
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SNT.RiftLoader")
except Exception:
    pass

RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), APP_NAME)
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")

# ---------- palette ----------
MAIN_BG = "#111111"
SIDEBAR = "#142a5c"
SIDEBAR_ACTIVE = "#24418a"
SIDEBAR_HOVER = "#1b3570"
FIELD = "#1c1c1c"
TILE = "#1e1e1e"
TILE_HOVER = "#2a2a2a"
TILE_ACTIVE = "#1f3d85"
BORDER = "#1d3a7a"
BTN = "#1a3170"
BTN_HOVER = "#24418a"
BAR = "#1f3a7a"
WHITE = "#ffffff"
TEXT = "#d6d6d6"
MUTED = "#8a8a8a"
DIM = "#3c3c3c"

HEAD_FONT = ("Segoe UI Black", 22)
BTN_FONT = ("Segoe UI Black", 11)
BODY_FONT = ("Century Gothic", 12)
SMALL_FONT = ("Century Gothic", 9)


# ---------- config ----------
def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------- widgets ----------
class FlatButton(tk.Label):
    """Flat button with hover, selected, and disabled states."""

    def __init__(self, master, text, command=None, bg=TILE, hover=TILE_HOVER, active=None,
                 fg=WHITE, font=BTN_FONT, disabled_fg=DIM, **kw):
        super().__init__(master, text=text, bg=bg, fg=fg, font=font, cursor="hand2", **kw)
        self.disabled_fg = disabled_fg
        self.colors = {"bg": bg, "hover": hover, "active": active or bg}
        self.command = command
        self.selected = False
        self.enabled = True
        self.bind("<Enter>", lambda e: self._paint(hover=True))
        self.bind("<Leave>", lambda e: self._paint())
        self.bind("<Button-1>", self._click)

    def _click(self, _):
        if self.enabled and self.command:
            self.command()

    def _paint(self, hover=False):
        if not self.enabled:
            self.configure(bg=self.colors["bg"], fg=self.disabled_fg, cursor="arrow")
            return
        self.configure(fg=WHITE, cursor="hand2")
        if self.selected:
            self.configure(bg=self.colors["active"])
        else:
            self.configure(bg=self.colors["hover"] if hover else self.colors["bg"])

    def set_selected(self, v):
        self.selected = v
        self._paint()

    def set_enabled(self, v):
        self.enabled = v
        self._paint()


class ProgressBar(tk.Canvas):
    def __init__(self, master, height):
        super().__init__(master, height=height, bg=FIELD, highlightthickness=0, bd=0)
        self.value = 0.0
        self.indeterminate = False
        self._pos = 0
        self.bind("<Configure>", lambda e: self._draw())

    def set(self, v):
        self.indeterminate = False
        self.value = max(0.0, min(100.0, v))
        self._draw()

    def pulse(self):
        if not self.indeterminate:
            self.indeterminate = True
            self._animate()

    def _animate(self):
        if not self.indeterminate:
            return
        self._pos = (self._pos + 8) % (self.winfo_width() + 160)
        self._draw()
        self.after(30, self._animate)

    def _draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if self.indeterminate:
            x = self._pos - 160
            self.create_rectangle(max(0, x), 0, min(w, x + 160), h, fill=BAR, outline="")
        elif self.value > 0:
            self.create_rectangle(0, 0, w * self.value / 100, h, fill=BAR, outline="")


# ---------- app ----------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.S = self.winfo_fpixels("1i") / 96  # Windows display scale
        self.title("Rift Loader")
        self.geometry(f"{self.px(1000)}x{self.px(690)}")
        self.minsize(self.px(880), self.px(640))
        self.configure(bg=MAIN_BG)
        try:
            self.iconbitmap(default=os.path.join(RES_DIR, "icon.ico"))
        except Exception:
            pass

        self.cfg = load_config()
        folder = self.cfg.get("folder") or DEFAULT_DIR
        self.folder = tk.StringVar(value=folder)
        self.mode = self.cfg.get("mode", "auto")
        self.events = queue.Queue()
        self.worker = None
        self.job = None
        self.last_path = None

        self._build_sidebar()
        self._build_main()
        self._select_mode(self.mode, save=False)
        self._refresh_ffmpeg()
        self.after(100, self._poll)
        self._paste_from_clipboard()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def px(self, n):
        return int(n * self.S)

    # ----- sidebar -----
    def _build_sidebar(self):
        sb = tk.Frame(self, bg=SIDEBAR, width=self.px(248))
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)

        tk.Label(sb, text="RIFT", bg=SIDEBAR, fg=WHITE, font=("Segoe UI Black", 22)).pack(pady=(self.px(22), 0))
        tk.Label(sb, text="LOADER", bg=SIDEBAR, fg=WHITE, font=("Century Gothic", 15)).pack(pady=(0, self.px(22)))

        nav = FlatButton(sb, "VIDEO LINK", bg=SIDEBAR, hover=SIDEBAR_HOVER, active=SIDEBAR_ACTIVE,
                         font=("Segoe UI Black", 13), pady=self.px(14))
        nav.pack(fill="x")
        nav.set_selected(True)

        tk.Label(sb, text="•  SNT  •", bg=SIDEBAR, fg=WHITE,
                 font=("Segoe UI Black", 22)).pack(side="bottom", pady=(self.px(10), self.px(18)))
        self.ff_btn = FlatButton(sb, "INSTALL FFMPEG", command=self.install_ffmpeg, bg=SIDEBAR,
                                 hover=SIDEBAR_HOVER, font=("Segoe UI Black", 10), pady=self.px(10),
                                 disabled_fg="#6f86b8")
        self.ff_btn.pack(side="bottom", fill="x")
        FlatButton(sb, "OPEN FOLDER", command=self._open_folder, bg=SIDEBAR, hover=SIDEBAR_HOVER,
                   font=("Segoe UI Black", 10), pady=self.px(10)).pack(side="bottom", fill="x")

    # ----- main content -----
    def _heading(self, parent, text, top):
        tk.Label(parent, text=text, bg=MAIN_BG, fg=WHITE, font=HEAD_FONT).pack(anchor="w", pady=(top, self.px(6)))

    def _field(self, parent, var=None):
        """Input field with blue border; returns (frame, entry)."""
        box = tk.Frame(parent, bg=FIELD, highlightthickness=self.px(2),
                       highlightbackground=BORDER, highlightcolor=BORDER)
        e = tk.Entry(box, textvariable=var, bg=FIELD, fg=TEXT, insertbackground=WHITE, relief="flat",
                     font=BODY_FONT, bd=0, selectbackground=BTN, selectforeground=WHITE)
        e.pack(side="left", fill="both", expand=True, padx=(self.px(14), self.px(6)), pady=self.px(12))
        return box, e

    def _build_main(self):
        m = tk.Frame(self, bg=MAIN_BG)
        m.pack(side="left", fill="both", expand=True, padx=(self.px(42), self.px(44)), pady=(self.px(10), self.px(22)))

        # LINK
        self._heading(m, "LINK", self.px(8))
        box, self.url = self._field(m)
        box.pack(fill="x")
        self.url.bind("<Return>", lambda e: self.start())
        self.go_btn = FlatButton(box, "DOWNLOAD", command=self._go_or_cancel, bg=BTN, hover=BTN_HOVER,
                                 padx=self.px(16))
        self.go_btn.pack(side="right", fill="y")
        self.url.bind("<Button-3>", lambda e: self._paste_from_clipboard(force=True))

        # TYPE
        self._heading(m, "TYPE", self.px(18))
        tiles = tk.Frame(m, bg=MAIN_BG)
        tiles.pack(anchor="w")
        self.tiles = {}
        for i, (text, val, note) in enumerate((("AUTO", "auto", ""), ("VIDEO", "video", ""),
                                               ("AUDIO", "audio", "MP3"), ("FILE", "file", ""))):
            col = tk.Frame(tiles, bg=MAIN_BG)
            col.grid(row=0, column=i, padx=(0, self.px(20)), sticky="n")
            t = FlatButton(col, text, command=lambda v=val: self._select_mode(v), bg=TILE,
                           hover=TILE_HOVER, active=TILE_ACTIVE, width=9, pady=self.px(14))
            t.pack()
            tk.Label(col, text=note, bg=MAIN_BG, fg=DIM, font=("Segoe UI Black", 9)).pack()
            self.tiles[val] = t

        # SAVE PATH
        self._heading(m, "SAVE PATH", self.px(22))
        pbox, self.path_entry = self._field(m, self.folder)
        pbox.pack(fill="x")
        self.path_entry.bind("<FocusOut>", lambda e: self._save())
        FlatButton(pbox, "CHANGE", command=self._choose_folder, bg=BTN, hover=BTN_HOVER,
                   padx=self.px(16)).pack(side="right", fill="y")

        # progress
        self.pct = tk.Label(m, text="", bg=MAIN_BG, fg=TEXT, font=SMALL_FONT, anchor="w")
        self.pct.pack(fill="x", pady=(self.px(34), self.px(4)))
        self.bar = ProgressBar(m, height=self.px(20))
        self.bar.pack(fill="x")

        # log
        self.log = tk.Text(m, height=5, bg=FIELD, fg=MUTED, relief="flat", font=SMALL_FONT, wrap="word",
                           state="disabled", highlightthickness=0, bd=0, padx=self.px(14), pady=self.px(12),
                           selectbackground=BTN)
        self.log.pack(fill="both", expand=True, pady=(self.px(26), 0))
        self._log("Ready. Paste a link and click DOWNLOAD.")

    # ----- config -----
    def _save(self):
        self.cfg["folder"] = self.folder.get().strip() or DEFAULT_DIR
        self.cfg["mode"] = self.mode
        save_config(self.cfg)

    def _on_close(self):
        self._save()
        self.destroy()

    # ----- helpers -----
    def _select_mode(self, val, save=True):
        self.mode = val
        for k, t in self.tiles.items():
            t.set_selected(k == val)
        if save:
            self._save()

    def _paste_from_clipboard(self, force=False):
        try:
            text = self.clipboard_get().strip()
        except tk.TclError:
            return
        if re.match(r"https?://", text) or force:
            self.url.delete(0, "end")
            self.url.insert(0, text)

    def _choose_folder(self):
        d = filedialog.askdirectory(initialdir=self.folder.get())
        if d:
            self.folder.set(os.path.normpath(d))
            self._save()

    def _open_folder(self):
        target = self.last_path
        if target and os.path.isfile(target):
            os.system(f'explorer /select,"{os.path.normpath(target)}"')
        else:
            folder = self.folder.get()
            os.makedirs(folder, exist_ok=True)
            os.startfile(folder)

    def _log(self, msg):
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _busy(self, busy):
        self.go_btn.configure(text="CANCEL" if busy else "DOWNLOAD")
        self._refresh_ffmpeg(busy)

    def _refresh_ffmpeg(self, busy=False):
        if find_ffmpeg():
            self.ff_btn.configure(text="FFMPEG ✔")
            self.ff_btn.set_enabled(False)
        else:
            self.ff_btn.configure(text="INSTALL FFMPEG")
            self.ff_btn.set_enabled(not busy)

    def _running(self):
        return self.worker is not None and self.worker.is_alive()

    # ----- actions -----
    def _go_or_cancel(self):
        if self._running():
            self.job.cancel.set()
            self.pct.configure(text="Cancelling...")
        else:
            self.start()

    def start(self):
        if self._running():
            return
        url = self.url.get().strip()
        if not re.match(r"https?://", url):
            messagebox.showwarning("Rift Loader", "Please enter a valid link (http:// or https://)")
            return
        folder = self.folder.get().strip() or DEFAULT_DIR
        try:
            os.makedirs(folder, exist_ok=True)
        except OSError as e:
            messagebox.showerror("Rift Loader", f"Could not open folder:\n{e}")
            return
        self._save()
        self.bar.set(0)
        self.pct.configure(text="")
        self._log(f"→ {url}")
        self.job = Downloader(url, folder, self.mode, self.events)
        self.worker = threading.Thread(target=self.job.run, daemon=True)
        self.worker.start()
        self._busy(True)

    def install_ffmpeg(self):
        if self._running() or find_ffmpeg():
            self._refresh_ffmpeg()
            return
        self.bar.set(0)
        self.job = FFmpegInstaller(self.events)
        self.worker = threading.Thread(target=self.job.run, daemon=True)
        self.worker.start()
        self._busy(True)

    def _poll(self):
        try:
            while True:
                kind, *data = self.events.get_nowait()
                if kind == "status":
                    self._log(data[0])
                    self._status = data[0]
                elif kind == "substatus":
                    self._extra = data[0]
                elif kind == "log":
                    self._log(data[0])
                elif kind == "progress":
                    done, total = data
                    extra = getattr(self, "_extra", "")
                    if total:
                        p = done * 100 / total
                        self.bar.set(p)
                        txt = f"{p:.0f}%    {human(done)} / {human(total)}"
                    else:
                        self.bar.pulse()
                        txt = human(done)
                    self.pct.configure(text=txt + (f"    {extra}" if extra else ""))
                elif kind == "done":
                    self.bar.set(100)
                    self.last_path = data[0]
                    self.pct.configure(text="100%    Done")
                    self._log(f"✔ Saved: {data[0]}")
                    self._busy(False)
                elif kind == "ff_done":
                    self.bar.set(100)
                    self.pct.configure(text="100%    FFmpeg installed")
                    self._log(f"✔ FFmpeg installed to {data[0]}")
                    self._busy(False)
                elif kind == "error":
                    self.bar.set(0)
                    self.pct.configure(text="Error")
                    self._log("✖ " + data[0])
                    self._busy(False)
                elif kind == "cancelled":
                    self.bar.set(0)
                    self.pct.configure(text="Cancelled")
                    self._log("Cancelled")
                    self._busy(False)
        except queue.Empty:
            pass
        self.after(100, self._poll)


if __name__ == "__main__":
    App().mainloop()
