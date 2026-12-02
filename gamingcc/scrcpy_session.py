"""Scrcpy process lifecycle: start, locate window, stop, safe cleanup."""
from __future__ import annotations
import os
from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, QTimer, Signal
from . import winembed
from .adb import CREATE_NO_WINDOW
from .scrcpy_args import TEXTURE_RE, build_args
from .settings import Settings

FIND_TIMEOUT_MS = 10000
FIND_INTERVAL_MS = 100


class ScrcpySession(QObject):
    state_changed = Signal(str)      # idle | starting | running | stopping
    window_ready = Signal(int)       # HWND of the scrcpy window
    log = Signal(str)
    finished = Signal(int, str)      # exit code, serial
    video_size = Signal(int, int)    # video frame size changed (e.g. phone rotated)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._proc = None
        self._state = "idle"
        self._serial = ""
        self._hwnd = 0
        self._elapsed = 0
        self._title = f"GCC-{os.getpid()}"
        self._finder = QTimer(self)
        self._finder.setInterval(FIND_INTERVAL_MS)
        self._finder.timeout.connect(self._poll_window)

    state = property(lambda self: self._state)
    serial = property(lambda self: self._serial)
    hwnd = property(lambda self: self._hwnd)

    def _set_state(self, s: str) -> None:
        if s != self._state:
            self._state = s
            self.state_changed.emit(s)

    def start(self, scrcpy_path: str, adb_path: str, serial: str, settings: Settings,
              title: str | None = None, extra: list[str] | None = None, version=None) -> bool:
        if self._state != "idle":
            return False
        self._title = title or f"GCC-{os.getpid()}"
        args = build_args(settings, serial, self._title, extra, version)
        p = QProcess(self)
        p.setProgram(scrcpy_path)
        p.setArguments(args)
        p.setWorkingDirectory(os.path.dirname(scrcpy_path) or ".")
        env = QProcessEnvironment.systemEnvironment()
        env.insert("ADB", adb_path)       # make scrcpy use the same adb binary/server
        p.setProcessEnvironment(env)
        p.setProcessChannelMode(QProcess.MergedChannels)
        if os.name == "nt":
            try:  # avoid a flashing console window
                p.setCreateProcessArgumentsModifier(
                    lambda a: setattr(a, "flags", a.flags | CREATE_NO_WINDOW))
            except Exception:
                pass
        p.readyRead.connect(self._on_output)
        p.finished.connect(self._on_finished)
        p.errorOccurred.connect(lambda err: self.log.emit(f"Scrcpy process error: {err}"))
        self._proc, self._serial, self._hwnd, self._elapsed = p, serial, 0, 0
        self.log.emit(f"$ {scrcpy_path} {' '.join(args)}")
        self._set_state("starting")
        p.start()
        self._finder.start()
        return True

    def _on_output(self) -> None:
        if self._proc:
            for line in bytes(self._proc.readAll()).decode("utf-8", "replace").splitlines():
                if line.strip():
                    self.log.emit(line)
                    m = TEXTURE_RE.search(line)
                    if m:
                        self.video_size.emit(int(m.group(1)), int(m.group(2)))

    def _poll_window(self) -> None:
        self._elapsed += FIND_INTERVAL_MS
        hwnd = winembed.find_window_by_title(self._title, int(self._proc.processId()) if self._proc else 0)
        if hwnd:
            self._finder.stop()
            self._hwnd = hwnd
            self._set_state("running")
            self.window_ready.emit(hwnd)
        elif self._elapsed >= FIND_TIMEOUT_MS:
            self._finder.stop()
            if self._state == "starting":
                self.log.emit("Scrcpy window did not appear within 10 s - see output above.")
                self.stop()

    def _on_finished(self, code: int, _status) -> None:
        self._finder.stop()
        serial = self._serial
        if self._proc is not None:
            QTimer.singleShot(3000, self._proc.deleteLater)   # free the finished QProcess
        self._proc = None
        self._hwnd = 0
        self._set_state("idle")
        self.log.emit(f"Scrcpy exited (code {code}).")
        self.finished.emit(code, serial)

    def stop(self) -> None:
        """Ask scrcpy to close, then force-kill if it lingers."""
        p = self._proc
        if p is None or self._state in ("idle", "stopping"):
            return
        self._finder.stop()
        self._set_state("stopping")
        winembed.post_close(self._hwnd)
        p.terminate()
        QTimer.singleShot(1500, lambda: p.state() != QProcess.NotRunning and p.kill())

    def shutdown_blocking(self) -> None:
        """App-exit cleanup: guarantee no orphan scrcpy process."""
        p = self._proc
        if p and p.state() != QProcess.NotRunning:
            winembed.post_close(self._hwnd)
            p.terminate()
            if not p.waitForFinished(1500):
                p.kill()
                p.waitForFinished(1000)
