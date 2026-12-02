from __future__ import annotations
import datetime, threading
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox,
    QPlainTextEdit, QPushButton, QSpinBox, QStackedWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QAbstractItemView)
from PySide6.QtGui import QGuiApplication
from .. import APP_NAME, APP_VERSION, CREDIT, STREAM_TITLE
from ..adb import Adb, AdbError, Device, find_tool
from ..device_monitor import DeviceMonitor
from ..scrcpy_args import MIN_SCRCPY, scrcpy_version, stream_geometry
from ..scrcpy_session import ScrcpySession
from ..settings import Settings, app_dir
from .. import winembed

# (title, key, enabled). Disabled entries arrive in later phases (no fake pages).
NAV = [("Dashboard", "dash", True), ("Device Connection", "dev", True),
       ("Live Zone  \u00b7 Screen Mirror", "live", True),
       ("Streamer Mode  \u00b7 for OBS", "stream", True),
       ("Gaming Zone  \u00b7 Keymapping (next)", "", False),
       ("Macro Studio  \u00b7 later", "", False),
       ("Performance Settings", "perf", True), ("Diagnostics", "diag", True)]


def _label(text="", name=""):
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    return l


class MainWindow(QMainWindow):
    info_ready = Signal(dict)
    log_sig = Signal(str)            # thread-safe log bridge

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME}  {APP_VERSION}")
        self.resize(1200, 760)
        self.settings = Settings.load()
        self.adb: Adb | None = None
        self.scrcpy_path: str | None = None
        self.devices: list[Device] = []
        self.monitor: DeviceMonitor | None = None
        self.resume_serial = ""          # set when a device vanished mid-session
        self._stream = False
        self._video = (0, 0)
        self.scrcpy_ver = None
        self._recheck_pending = False
        self._last_start: dict = {}
        self.user_stopped = False
        self.session = ScrcpySession(self)
        self.session.log.connect(self.log)
        self.session.state_changed.connect(self._on_session_state)
        self.session.video_size.connect(self._on_video_size)
        self.session.window_ready.connect(self._on_window_ready)
        self.session.finished.connect(self._on_session_finished)
        self.info_ready.connect(self._show_info)

        self._build_ui()
        self.log_sig.connect(self._append_log)
        self.log(f"{APP_NAME} {APP_VERSION} started.  {CREDIT}")
        self.detect_tools()

    # ---------------------------------------------------------------- UI
    def _build_ui(self):
        root = QWidget(objectName="root")
        self.setCentralWidget(root)
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.nav = QListWidget(objectName="nav")
        self.nav.setFixedWidth(200)
        self.stack = QStackedWidget()
        self.pages: dict[str, int] = {}
        builders = {"dash": self._page_dash, "dev": self._page_dev, "live": self._page_live, "stream": self._page_stream,
                    "perf": self._page_perf, "diag": self._page_diag}
        for title, key, enabled in NAV:
            it = QListWidgetItem(title)
            it.setData(Qt.UserRole, key)
            if not enabled:
                it.setFlags(Qt.NoItemFlags)
            self.nav.addItem(it)
            if enabled:
                self.pages[key] = self.stack.addWidget(builders[key]())
        self.nav.currentItemChanged.connect(
            lambda cur, _: cur and cur.data(Qt.UserRole) and
            self.stack.setCurrentIndex(self.pages[cur.data(Qt.UserRole)]))
        h.addWidget(self.nav)
        h.addWidget(self.stack, 1)
        self.nav.setCurrentRow(0)

        self.status_msg = _label("Starting...", "muted")
        self.statusBar().addWidget(self.status_msg, 1)
        self.statusBar().addPermanentWidget(_label(CREDIT, "credit"))

    def _page(self, title):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.addWidget(_label(title, "h1"))
        return w, lay

    def _page_dash(self):
        w, lay = self._page("Dashboard")
        box = QGroupBox("Status")
        f = QFormLayout(box)
        self.d_adb, self.d_scrcpy, self.d_dev, self.d_sess = (_label() for _ in range(4))
        for k, v in (("ADB", self.d_adb), ("Scrcpy", self.d_scrcpy),
                     ("Device", self.d_dev), ("Session", self.d_sess)):
            f.addRow(k, v)
        lay.addWidget(box)
        row = QHBoxLayout()
        self.d_start = QPushButton("Start Mirroring", objectName="primary")
        self.d_start.clicked.connect(self.start_default)
        self.d_stop = QPushButton("Stop")
        self.d_stop.clicked.connect(self.stop_mirroring)
        row.addWidget(self.d_start)
        row.addWidget(self.d_stop)
        row.addStretch(1)
        lay.addLayout(row)
        about = QGroupBox("About")
        al = QVBoxLayout(about)
        al.addWidget(_label(f"{APP_NAME}  \u2014  version {APP_VERSION}"))
        al.addWidget(_label("Scrcpy-based live control of your real Android phone. "
                            "Not an emulator; no recording or background services.", "muted"))
        al.addWidget(_label(CREDIT, "credit"))
        lay.addWidget(about)
        lay.addStretch(1)
        return w

    def _page_dev(self):
        w, lay = self._page("Device Connection")
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Device", "Serial", "State", "Link"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.itemSelectionChanged.connect(self._selection_changed)
        lay.addWidget(self.table, 1)
        self.dev_hint = _label("", "muted")
        self.dev_hint.setWordWrap(True)
        lay.addWidget(self.dev_hint)
        self.dev_info = _label("", "muted")
        lay.addWidget(self.dev_info)
        row = QHBoxLayout()
        b_ref = QPushButton("Refresh")
        b_ref.clicked.connect(lambda: self.monitor and self.monitor.refresh_now())
        b_srv = QPushButton("Restart ADB Server")
        b_srv.clicked.connect(self.restart_adb)
        self.b_mirror = QPushButton("Mirror Selected", objectName="primary")
        self.b_mirror.clicked.connect(lambda: self.start_mirroring(self.selected_serial()))
        self.b_stop = QPushButton("Stop")
        self.b_stop.clicked.connect(self.stop_mirroring)
        for b in (b_ref, b_srv, self.b_mirror, self.b_stop):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addWidget(_label("Enable Developer options \u2192 USB debugging on the phone, connect via USB, "
                             "and accept the authorization prompt.", "muted"))
        return w

    def _page_live(self):
        w, lay = self._page("Live Zone")
        lay.addWidget(_label("Pure screen mirror: your phone in its own clean, resizable window "
                             "(drag to move, Alt+F = fullscreen). Nothing else is drawn on it.", "muted"))
        self.live_note = _label("No active session.")
        self.live_note.setWordWrap(True)
        lay.addSpacing(10)
        lay.addWidget(self.live_note)
        row = QHBoxLayout()
        b1 = QPushButton("Start Mirror", objectName="primary")
        b1.clicked.connect(self.start_default)
        b2 = QPushButton("Show Window")
        b2.clicked.connect(lambda: winembed.focus(self.session.hwnd))
        b3 = QPushButton("Stop")
        b3.clicked.connect(self.stop_mirroring)
        self.live_btns = (b1, b2, b3)
        for b in self.live_btns:
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        lay.addStretch(1)
        return w

    def _page_stream(self):
        w, lay = self._page("Streamer Mode")
        lay.addWidget(_label("One click: a window titled exactly \u201c%s\u201d opens on the right side of your "
                             "screen with ONLY the phone screen \u2014 no menus, no extras." % STREAM_TITLE, "muted"))
        self.stream_note = _label("Not running.")
        self.stream_note.setWordWrap(True)
        lay.addSpacing(8)
        lay.addWidget(self.stream_note)
        row = QHBoxLayout()
        b1 = QPushButton("Open Streamer Window", objectName="primary")
        b1.clicked.connect(self.start_stream)
        b2 = QPushButton("Stop")
        b2.clicked.connect(self.stop_mirroring)
        self.stream_btns = (b1, b2)
        row.addWidget(b1)
        row.addWidget(b2)
        row.addStretch(1)
        lay.addLayout(row)
        box = QGroupBox("OBS setup")
        bl = QVBoxLayout(box)
        for t in ("1. OBS \u2192 Sources \u2192 + \u2192 Window Capture.",
                  "2. Window: choose  [scrcpy.exe]: %s" % STREAM_TITLE,
                  "3. Capture Method: Windows 10 (1903 and up); untick \u201cCapture Cursor\u201d.",
                  "4. If OBS shows black: Performance Settings \u2192 Render driver \u2192 direct3d or software, then reopen.",
                  "5. Keep the window un-minimized (minimized windows are not captured). Use Display Capture only as a last resort.",
                  "6. Game sound: tick \u201cForward phone audio\u201d in Performance Settings, then in OBS add Application Audio Capture \u2192 scrcpy.exe."):
            bl.addWidget(_label(t, "muted"))
        lay.addWidget(box)
        lay.addStretch(1)
        return w

    def _page_perf(self):
        w, lay = self._page("Performance Settings")
        s = self.settings
        box = QGroupBox("Stream (applies on next session start)")
        f = QFormLayout(box)
        self.c_size = QComboBox()
        for label, v in (("Native", 0), ("720", 720), ("1024", 1024), ("1280", 1280),
                         ("1600", 1600), ("1920", 1920)):
            self.c_size.addItem(label, v)
        self.c_size.setCurrentIndex(max(0, self.c_size.findData(s.max_size)))
        self.c_fps = QComboBox()
        for v in (30, 60, 90, 120):
            self.c_fps.addItem(str(v), v)
        self.c_fps.setCurrentIndex(max(0, self.c_fps.findData(s.max_fps)))
        self.s_bitrate = QSpinBox()
        self.s_bitrate.setRange(1, 50)
        self.s_bitrate.setSuffix(" Mbps")
        self.s_bitrate.setValue(s.bitrate_mbps)
        self.c_codec = QComboBox()
        self.c_codec.addItems(["h264", "h265", "av1"])
        self.c_codec.setCurrentText(s.codec)
        self.c_render = QComboBox()
        self.c_render.addItems(["auto", "direct3d", "opengl", "software"])
        self.c_render.setCurrentText(s.render_driver)
        f.addRow("Max resolution (long side)", self.c_size)
        f.addRow("Max FPS", self.c_fps)
        f.addRow("Bitrate", self.s_bitrate)
        f.addRow("Codec", self.c_codec)
        f.addRow("Render driver (OBS black screen fix)", self.c_render)
        self.c_orient = QComboBox()
        for label, v in (("Follow phone (auto-rotate)", "auto"), ("Lock to current orientation", "lock"),
                         ("Natural portrait (0\u00b0)", "0"), ("Rotate 90\u00b0", "90"),
                         ("Rotate 270\u00b0", "270")):
            self.c_orient.addItem(label, v)
        self.c_orient.setCurrentIndex(max(0, self.c_orient.findData(s.orientation)))
        f.addRow("Screen orientation", self.c_orient)
        self.k_full = QCheckBox("Start mirror fullscreen")
        self.k_top = QCheckBox("Keep mirror window on top")
        self.k_view = QCheckBox("View only (no input)")
        self.k_awake = QCheckBox("Keep phone awake")
        self.k_screen = QCheckBox("Turn phone screen off while mirroring")
        self.k_recon = QCheckBox("Auto-reconnect after cable re-plug")
        self.k_min = QCheckBox("Minimize control panel when Streamer window opens")
        self.k_audio = QCheckBox("Forward phone audio to PC (Android 11+, adds a little latency)")
        for k, v in ((self.k_full, s.fullscreen), (self.k_top, s.always_on_top), (self.k_view, s.view_only), (self.k_awake, s.stay_awake),
                     (self.k_screen, s.turn_screen_off), (self.k_recon, s.auto_reconnect),
                     (self.k_min, s.stream_minimize), (self.k_audio, s.audio)):
            k.setChecked(v)
            f.addRow(k)
        lay.addWidget(box)
        pbox = QGroupBox("Tool paths (blank = auto-detect: tools/ folder, then PATH)")
        pf = QFormLayout(pbox)
        self.e_adb, self.e_scr = QLineEdit(s.adb_path), QLineEdit(s.scrcpy_path)
        for lab, e in (("adb.exe", self.e_adb), ("scrcpy.exe", self.e_scr)):
            r = QHBoxLayout()
            r.addWidget(e, 1)
            b = QPushButton("Browse")
            b.clicked.connect(lambda _=False, ed=e: self._browse(ed))
            r.addWidget(b)
            pf.addRow(lab, r)
        lay.addWidget(pbox)
        save = QPushButton("Save && Re-detect Tools", objectName="primary")
        save.clicked.connect(self.save_settings)
        lay.addWidget(save, 0, Qt.AlignLeft)
        lay.addStretch(1)
        return w

    def _page_diag(self):
        w, lay = self._page("Diagnostics")
        self.diag_info = _label("", "muted")
        self.diag_info.setWordWrap(True)
        lay.addWidget(self.diag_info)
        self.logview = QPlainTextEdit(readOnly=True)
        self.logview.setMaximumBlockCount(2000)
        lay.addWidget(self.logview, 1)
        row = QHBoxLayout()
        b1 = QPushButton("Copy Log")
        b1.clicked.connect(lambda: QApplication.clipboard().setText(self.logview.toPlainText()))
        b2 = QPushButton("Clear")
        b2.clicked.connect(self.logview.clear)
        row.addWidget(b1)
        row.addWidget(b2)
        row.addStretch(1)
        lay.addLayout(row)
        return w

    # ------------------------------------------------------------- helpers
    def log(self, msg: str):
        """Safe to call from any thread."""
        self.log_sig.emit(f"[{datetime.datetime.now():%H:%M:%S}] {msg}")

    def _append_log(self, line: str):
        self.logview.appendPlainText(line)

    def set_status(self, msg: str):
        self.status_msg.setText(msg)

    @staticmethod
    def _set(lbl: QLabel, text: str, kind: str):
        lbl.setText(text)
        lbl.setObjectName(kind)
        lbl.style().unpolish(lbl)
        lbl.style().polish(lbl)

    def _browse(self, edit: QLineEdit):
        p, _ = QFileDialog.getOpenFileName(self, "Select executable", "", "Executable (*.exe);;All (*)")
        if p:
            edit.setText(p)

    def save_settings(self):
        s = self.settings
        s.max_size, s.max_fps = self.c_size.currentData(), self.c_fps.currentData()
        s.bitrate_mbps, s.codec = self.s_bitrate.value(), self.c_codec.currentText()
        s.fullscreen, s.always_on_top = self.k_full.isChecked(), self.k_top.isChecked()
        s.view_only = self.k_view.isChecked()
        s.stay_awake, s.turn_screen_off = self.k_awake.isChecked(), self.k_screen.isChecked()
        s.auto_reconnect = self.k_recon.isChecked()
        s.orientation = self.c_orient.currentData()
        s.audio = self.k_audio.isChecked()
        s.render_driver, s.stream_minimize = self.c_render.currentText(), self.k_min.isChecked()
        s.adb_path, s.scrcpy_path = self.e_adb.text().strip(), self.e_scr.text().strip()
        try:
            s.save()
            self.log("Settings saved.")
        except OSError as e:
            self.log(f"Could not save settings: {e}")
        self.detect_tools()

    # ------------------------------------------------------- tool detection
    def detect_tools(self):
        if self.monitor:
            self.monitor.stop()
            self.monitor = None
        adb_p = find_tool("adb", self.settings.adb_path)
        scr_p = find_tool("scrcpy", self.settings.scrcpy_path)
        self.scrcpy_path = scr_p
        lines = []
        self.adb = None
        if adb_p:
            self.adb = Adb(adb_p)
            try:
                ver = self.adb.version()
                self._set(self.d_adb, f"{ver}", "ok")
                lines.append(f"adb: {adb_p}  ({ver})")
            except AdbError as e:
                self._set(self.d_adb, f"Found but failed: {e}", "bad")
                lines.append(f"adb: {adb_p} FAILED: {e}")
                self.adb = None
        else:
            self._set(self.d_adb, "Not found - put platform-tools in tools/ (see README)", "bad")
            lines.append("adb: NOT FOUND")
        if scr_p:
            v = scrcpy_version(scr_p)
            self.scrcpy_ver = v
            if v is None:
                self._set(self.d_scrcpy, "Found but version unreadable", "warn")
            elif v < MIN_SCRCPY:
                self._set(self.d_scrcpy, f"v{'.'.join(map(str, v))} is too old (need 2.0+)", "bad")
                self.scrcpy_path = None
            else:
                self._set(self.d_scrcpy, f"v{'.'.join(map(str, v))}", "ok")
            lines.append(f"scrcpy: {scr_p}  ({v})")
        else:
            self._set(self.d_scrcpy, "Not found - put scrcpy in tools/scrcpy/ (see README)", "bad")
            lines.append("scrcpy: NOT FOUND")
        lines.append(f"app dir: {app_dir()}")
        self.diag_info.setText("\n".join(lines))
        for ln in lines:
            self.log(ln)
        if self.adb:
            self.monitor = DeviceMonitor(self.adb, self.settings.poll_interval_s, self)
            self.monitor.devices_changed.connect(self._on_devices)
            self.monitor.adb_error.connect(lambda m: self.log(f"ADB error: {m}"))
            self.monitor.start()
            self.set_status("Waiting for devices...")
        else:
            self._on_devices([])
            self.set_status("ADB not available")
        self._refresh_buttons()

    def restart_adb(self):
        if not self.adb:
            return
        adb = self.adb
        self.set_status("Restarting ADB server...")

        def work():
            try:
                adb.run(["kill-server"], timeout=10)
                adb.start_server()
            except AdbError as e:
                self.log(f"ADB restart failed: {e}")

        threading.Thread(target=work, daemon=True).start()

    # ---------------------------------------------------------- devices
    def selected_serial(self) -> str:
        rows = self.table.selectionModel().selectedRows()
        return self.table.item(rows[0].row(), 1).text() if rows else ""

    def _on_devices(self, devs: list):
        self.devices = devs
        keep = self.selected_serial()
        self.table.setRowCount(len(devs))
        for r, d in enumerate(devs):
            for c, txt in enumerate((d.model.replace("_", " ") or "(unknown)", d.serial,
                                     d.state, "USB" if d.is_usb else "Network")):
                self.table.setItem(r, c, QTableWidgetItem(txt))
            if d.serial == keep:
                self.table.selectRow(r)
        ready = [d for d in devs if d.ready]
        if ready and not self.table.selectionModel().hasSelection():
            pref = next((i for i, d in enumerate(devs) if d.serial == self.settings.last_serial and d.ready),
                        next(i for i, d in enumerate(devs) if d.ready))
            self.table.selectRow(pref)
        if ready:
            self._set(self.d_dev, ", ".join(d.label for d in ready), "ok")
            self.set_status(f"{len(ready)} device(s) ready")
        elif devs:
            self._set(self.d_dev, f"{devs[0].label}: {devs[0].hint}", "warn")
            self.set_status(devs[0].hint)
        else:
            self._set(self.d_dev, "No device detected", "bad")
            self.set_status("No device - connect phone via USB with USB debugging on")
        self.log(f"Devices: {[(d.serial, d.state) for d in devs] or 'none'}")
        self._handle_disconnect_reconnect()
        self._selection_changed()
        self._refresh_buttons()

    def _handle_disconnect_reconnect(self):
        ready = {d.serial for d in self.devices if d.ready}
        active = self.session.serial if self.session.state in ("starting", "running") else ""
        if active and active not in ready:
            if not self._recheck_pending:        # ignore a one-poll adb hiccup: re-check in 3 s
                self._recheck_pending = True
                QTimer.singleShot(3000, self._recheck_active)
        elif self.resume_serial and self.resume_serial in ready and self.session.state == "idle":
            serial, self.resume_serial = self.resume_serial, ""
            self.log(f"Device {serial} is back - resuming mirroring.")
            self.start_mirroring(serial, **self._last_start)      # same mode (Live / Streamer) as before

    def _recheck_active(self):
        self._recheck_pending = False
        ready = {d.serial for d in self.devices if d.ready}
        active = self.session.serial if self.session.state in ("starting", "running") else ""
        if active and active not in ready:
            self.log(f"Device {active} disconnected - stopping session.")
            self.resume_serial = active if self.settings.auto_reconnect else ""
            self.user_stopped = True
            self.session.stop()

    def _selection_changed(self):
        serial = self.selected_serial()
        d = next((x for x in self.devices if x.serial == serial), None)
        self.dev_hint.setText(d.hint if d else "")
        self.dev_info.setText("")
        if d and d.ready and self.adb:
            adb = self.adb

            def work():
                try:
                    self.info_ready.emit({"serial": serial, **adb.device_info(serial)})
                except AdbError as e:
                    self.log(f"Device info failed: {e}")

            threading.Thread(target=work, daemon=True).start()
        self._refresh_buttons()

    def _show_info(self, info: dict):
        if info.get("serial") == self.selected_serial():
            self.dev_info.setText("  |  ".join(f"{k}: {v}" for k, v in info.items()
                                               if k != "serial" and v))

    # ---------------------------------------------------------- session
    def start_default(self):
        ready = [d for d in self.devices if d.ready]
        pref = next((d for d in ready if d.serial == self.settings.last_serial), ready[0] if ready else None)
        self.start_mirroring(pref.serial if pref else "")

    def start_stream(self):
        ready = [d for d in self.devices if d.ready]
        if not ready:
            QMessageBox.information(self, APP_NAME, "No ready device. Connect the phone with USB debugging on.")
            return
        d = next((x for x in ready if x.serial == self.settings.last_serial), ready[0])
        dev_w, dev_h = 1080, 2340
        if self.adb:
            try:
                a, b = self.adb.device_info(d.serial).get("Resolution", "").lower().split("x")
                dev_w, dev_h = int(a), int(b)
            except (AdbError, ValueError):
                pass
        scr = QGuiApplication.primaryScreen()
        r, g = scr.devicePixelRatio(), scr.geometry()
        x, y, w, h = stream_geometry(int(g.width() * r), int(g.height() * r), dev_w, dev_h, self.settings.max_size)
        extra = ["--window-x", str(x), "--window-y", str(y), "--window-width", str(w), "--window-height", str(h)]
        self.start_mirroring(d.serial, title=STREAM_TITLE, extra=extra, stream=True)

    def start_mirroring(self, serial: str, title: str | None = None, extra: list | None = None,
                        stream: bool = False):
        if not serial:
            QMessageBox.information(self, APP_NAME, "No ready device selected.")
            return
        if not (self.adb and self.scrcpy_path):
            QMessageBox.warning(self, APP_NAME, "ADB and/or scrcpy not available. See Diagnostics.")
            return
        d = next((x for x in self.devices if x.serial == serial), None)
        if not d or not d.ready:
            QMessageBox.warning(self, APP_NAME, d.hint if d else "Device not found.")
            return
        self.user_stopped = False
        self._stream = stream
        self._last_start = {"title": title, "extra": extra, "stream": stream}
        self.settings.last_serial = serial
        self.live_note.setText(f"Starting session for {d.label} ...")
        if self.session.start(self.scrcpy_path, self.adb.path, serial, self.settings, title, extra,
                              self.scrcpy_ver):
            try:
                self.settings.save()
            except OSError:
                pass

    def stop_mirroring(self):
        self.resume_serial = ""
        self.user_stopped = True
        self.session.stop()

    def _on_window_ready(self, hwnd: int):
        self._apply_fit()
        self.live_note.setText("Live - the phone is open in the mirror window. Click it to control the phone.")
        self.set_status("Mirroring")
        if getattr(self, "_stream", False):
            self.stream_note.setText("Streaming window is open: \u201c%s\u201d (OBS \u2192 Window Capture)." % STREAM_TITLE)
            if self.settings.stream_minimize:
                self.showMinimized()

    def _on_video_size(self, w: int, h: int):
        self._video = (w, h)
        self.log(f"Video size: {w}x{h} ({'landscape' if w >= h else 'portrait'})")
        self._apply_fit()

    def _apply_fit(self):
        """Make the mirror window follow phone rotation (portrait <-> landscape)."""
        if self.session.hwnd and self._video[0] > 0:
            winembed.fit_window(self.session.hwnd, *self._video,
                                anchor="right" if self._stream else "center")

    def _on_session_state(self, st: str):
        self._set(self.d_sess, {"idle": "Stopped", "starting": "Starting...", "running": "Running",
                                "stopping": "Stopping..."}[st],
                  "ok" if st == "running" else "warn" if st != "idle" else "muted")
        self._refresh_buttons()

    def _on_session_finished(self, code: int, serial: str):
        self._video = (0, 0)
        if self._stream and self.settings.stream_minimize and self.isMinimized():
            self.showNormal()
        if not self.user_stopped and code != 0:
            self.live_note.setText("Session ended unexpectedly - see Diagnostics.")
            self.set_status(f"Scrcpy exited with code {code}")
        else:
            self.live_note.setText("No active session.")
            self.stream_note.setText("Not running.")
        self._handle_disconnect_reconnect()

    def _refresh_buttons(self):
        busy = self.session.state != "idle"
        can = bool(self.adb and self.scrcpy_path) and not busy
        has_ready = any(d.ready for d in self.devices)
        sel = next((x for x in self.devices if x.serial == self.selected_serial()), None)
        self.d_start.setEnabled(can and has_ready)
        self.d_stop.setEnabled(busy)
        if hasattr(self, 'stream_btns'):
            self.stream_btns[0].setEnabled(can and has_ready)
            self.stream_btns[1].setEnabled(busy)
        if hasattr(self, 'live_btns'):
            self.live_btns[0].setEnabled(can and has_ready)
            self.live_btns[1].setEnabled(self.session.state == 'running')
            self.live_btns[2].setEnabled(busy)
        self.b_mirror.setEnabled(can and bool(sel and sel.ready))
        self.b_stop.setEnabled(busy)

    def closeEvent(self, e):
        if self.session.state in ("starting", "running"):
            r = QMessageBox.question(self, APP_NAME, "Mirroring is running. Closing this app will also close the "
                                     "mirror / streamer window. Close anyway?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                e.ignore()
                return
        self.resume_serial = ""
        try:
            self.settings.save()
        except OSError:
            pass
        if self.monitor:
            self.monitor.stop()
        self.session.shutdown_blocking()
        super().closeEvent(e)
