"""Background ADB poller. Emits only when the device list actually changes."""
from __future__ import annotations
import threading
from PySide6.QtCore import QThread, Signal
from .adb import Adb, AdbError


class DeviceMonitor(QThread):
    devices_changed = Signal(list)    # list[Device]
    adb_error = Signal(str)

    def __init__(self, adb: Adb, interval_s: float = 2.0, parent=None):
        super().__init__(parent)
        self._adb = adb
        self._interval = max(0.5, interval_s)
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._last = None
        self._last_err = ""

    def refresh_now(self) -> None:
        self._wake.set()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        self.wait(3000)

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                devs = self._adb.devices()
                self._last_err = ""
                if devs != self._last:
                    self._last = devs
                    self.devices_changed.emit(devs)
            except AdbError as e:
                if str(e) != self._last_err:
                    self._last_err = str(e)
                    self.adb_error.emit(str(e))
                if self._last != []:
                    self._last = []
                    self.devices_changed.emit([])
            self._wake.wait(self._interval)
            self._wake.clear()
