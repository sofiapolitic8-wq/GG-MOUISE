"""Pure helpers for building scrcpy command lines (no Qt, unit-testable)."""
from __future__ import annotations
import re, subprocess
from .adb import CREATE_NO_WINDOW
from .settings import Settings

MIN_SCRCPY = (2, 0)
# scrcpy logs the video frame size at start ("Initial texture") and on every rotation ("New texture")
TEXTURE_RE = re.compile(r"(?:Initial|New) texture:\s*(\d+)x(\d+)")


def orientation_args(mode: str, version=None) -> list[str]:
    """Video orientation flags. auto = follow the phone (scrcpy default)."""
    if mode in ("", "auto"):
        return []
    new = version is None or tuple(version) >= (3, 0)
    if mode == "lock":
        return ["--capture-orientation=@"] if new else ["--lock-video-orientation"]
    if mode in ("0", "90", "180", "270"):
        return [f"--capture-orientation=@{mode}"] if new else [f"--lock-video-orientation={mode}"]
    return []


def build_args(s: Settings, serial: str, title: str, extra: list[str] | None = None,
               version=None) -> list[str]:
    a = ["--serial", serial, "--window-title", title,
         "--video-codec", s.codec, "--max-fps", str(s.max_fps),
         "--video-bit-rate", f"{s.bitrate_mbps}M"]
    if not s.audio:
        a.append("--no-audio")
    if s.max_size > 0:
        a += ["--max-size", str(s.max_size)]
    if s.fullscreen:
        a.append("--fullscreen")
    if s.always_on_top:
        a.append("--always-on-top")
    if s.view_only:
        a.append("--no-control")
    elif s.stay_awake:
        a.append("--stay-awake")
    if s.turn_screen_off and not s.view_only:      # scrcpy refuses it without control
        a.append("--turn-screen-off")
    if s.render_driver != "auto":
        a += ["--render-driver", s.render_driver]
    return a + orientation_args(s.orientation, version) + (extra or [])


def stream_geometry(screen_w: int, screen_h: int, dev_w: int, dev_h: int, max_size: int = 0,
                    margin: int = 20):
    """Window rect (x, y, w, h) in physical px: right side of the screen, phone aspect ratio."""
    if dev_w <= 0 or dev_h <= 0:
        dev_w, dev_h = 1080, 2340
    h = int(screen_h * 0.85)
    if max_size > 0:
        h = min(h, max_size)
    w = round(h * dev_w / dev_h)
    if w > screen_w // 2:                      # landscape device: limit by width
        w = screen_w // 2
        h = round(w * dev_h / dev_w)
    return max(screen_w - w - margin, 0), max((screen_h - h) // 2, 0), w, h


def parse_version(text: str):
    m = re.search(r"scrcpy\s+(\d+)\.(\d+)(?:\.(\d+))?", text)
    return tuple(int(x) for x in m.groups() if x is not None) if m else None


def scrcpy_version(path: str):
    try:
        r = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=8,
                           creationflags=CREATE_NO_WINDOW, errors="replace")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_version(r.stdout + r.stderr)
