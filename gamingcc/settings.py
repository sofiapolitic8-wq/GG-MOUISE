"""Portable settings: stored in <app dir>/data/settings.json."""
from __future__ import annotations
import json, os, sys
from dataclasses import dataclass, asdict, fields
from pathlib import Path


def app_dir() -> Path:
    """Folder containing the app (exe folder when frozen, project root otherwise)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    d = app_dir() / "data"
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class Settings:
    adb_path: str = ""            # empty = auto-detect
    scrcpy_path: str = ""         # empty = auto-detect
    max_size: int = 1280          # 0 = device native
    max_fps: int = 60
    bitrate_mbps: int = 8
    codec: str = "h264"           # h264 | h265 | av1
    view_only: bool = False       # True = mirror only, no input
    fullscreen: bool = False      # start mirror window fullscreen
    always_on_top: bool = False
    render_driver: str = "auto"   # auto | direct3d | opengl | software (try if OBS shows black)
    audio: bool = False           # forward phone audio to PC (Android 11+); off = lowest latency
    orientation: str = "auto"     # auto | lock | 0 | 90 | 270
    stream_minimize: bool = True  # minimize control panel when streamer window opens
    stay_awake: bool = True
    turn_screen_off: bool = False
    auto_reconnect: bool = True
    poll_interval_s: float = 2.0
    last_serial: str = ""

    @staticmethod
    def path() -> Path:
        return data_dir() / "settings.json"

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        p = path or cls.path()
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        s = cls()
        for f in fields(cls):
            if f.name in raw and isinstance(raw[f.name], type(getattr(s, f.name))):
                setattr(s, f.name, raw[f.name])
        return s

    def save(self, path: Path | None = None) -> None:
        p = path or self.path()
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        os.replace(tmp, p)
