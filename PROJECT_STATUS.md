# PROJECT STATUS  —  Gaming Control Center
CREDIT — ROSHAN.PY
Checkpoint: **Phase 1 complete (code-complete, hardware/Windows testing pending)** — version 0.1.5-phase1

## Stack
Python 3.10+, PySide6 (Qt 6) GUI, ctypes/Win32 for window embedding, scrcpy 2.0+ (subprocess) + adb (subprocess). Pure-Python core modules (no Qt) are unit-tested.

## Completed (Phase 1)
- Project layout, settings (portable JSON in data/), dark-themed GUI with sidebar
- Auto-detect adb/scrcpy (configured path > tools/ > PATH), version checks (scrcpy >= 2.0)
- Background device polling (`adb devices -l`), states: ready / unauthorized / offline / no permissions, USB vs network, device info (model, Android, resolution)
- Scrcpy session manager: start, window discovery by unique title, Win32 embedding into the Live Screen page, graceful stop then force-kill, guaranteed cleanup on exit, log capture
- Disconnect handling + optional auto-resume on re-plug
- Performance Settings page (resolution, FPS, bitrate, codec, view-only, embed, stay-awake, screen-off, auto-reconnect, tool paths) — wired to scrcpy args
- Diagnostics page (tool info + live log, copy/clear)
- Credit "CREDIT — ROSHAN.PY" in footer, Dashboard About, startup log line

## Tested
- VERIFIED (Linux sandbox): 6 unit tests pass (adb output parsing, scrcpy args, version parsing, settings load/save, credit string); all files byte-compile.
- NOT VERIFIED — requires Windows + real phone: GUI rendering, PySide6 import/run, scrcpy launch, window embedding/resizing, disconnect/resume, console-window suppression, input focus inside embedded window. The sandbox had no PySide6, no network, no Windows, no phone.

## Phase 1.1 (after user's Windows test)
User confirmed: adb detection, device info and scrcpy mirroring WORK on a real phone (SM-M356B, Android 16, USB).
Bug found: embedding the SDL scrcpy window as a Win32 child rendered tiny / zoomed and bled over other pages.
Fix: embedding REMOVED. Live Zone now = scrcpy in its own clean native window (resizable, Alt+F fullscreen); app page has Start/Show Window/Stop. Settings: embed replaced by fullscreen + always-on-top. embed_host.py deleted. (Fix itself untested on hardware.)

## Phase 1.2 — Streamer Mode (user request)
Sidebar page "Streamer Mode": one button opens scrcpy as a window titled exactly `ROSHAN.PY` (STREAM_TITLE), placed on the right side of the primary screen at phone aspect ratio (stream_geometry, unit-tested), phone screen only. OBS: Window Capture -> `[scrcpy.exe]: ROSHAN.PY`. Settings: render_driver (auto/direct3d/opengl/software) as black-screen workaround, stream_minimize. UNTESTED with real OBS/phone; OBS black-screen behaviour with SDL windows varies by GPU/driver, hence the render-driver option.

## Phase 1.3 — Rotation (user screenshot: Free Fire landscape letterboxed inside portrait window)
- ScrcpySession parses scrcpy log line `New texture: WxH` -> `video_size` signal (ASSUMES this log line exists in the installed scrcpy; verify in Diagnostics: look for "Video size: ..." lines).
- main_window `_apply_fit` -> winembed.fit_window: resizes the window client area to the video aspect (keeps long side, clamps to monitor work area, skips fullscreen/maximized/minimized, anchors right in Streamer mode, centered in Live Zone). Pure math in gamingcc/geometry.py (unit-tested).
- Settings -> Screen orientation: auto (follow phone, default) / lock current / 0 / 90 / 270 via `--capture-orientation` (scrcpy>=3) or `--lock-video-orientation` (2.x).
- Manual fallback built into scrcpy: double-click the black border to remove it.
UNTESTED on hardware.

## Phase 1.4 — self-audit fixes (no new user report; code review)
1. Window lookup now also checks the owning PID + visibility (a folder/tab titled "ROSHAN.PY" could be grabbed before).
2. Auto-resume after cable re-plug now restores the SAME mode (Streamer title/geometry) instead of falling back to Live.
3. Disconnect is debounced (3 s re-check) so one adb hiccup does not kill a running game mirror.
4. Rotation regex also matches scrcpy's start-up line `Initial texture: WxH` (needed when the game is already landscape at launch); regex moved to scrcpy_args.TEXTURE_RE (tested).
5. `--turn-screen-off` no longer passed with View only (scrcpy rejects it without control).
6. `wm size` parsing prefers "Override size" when present.
7. Control panel restores after the Streamer window closes; finished QProcess objects are freed.
Still unverified on hardware: all of the above + Phase 1.3 rotation. Unit tests: 11 pass.

## Phase 1.5 — annoyance pass
- Closing the control panel while mirroring/streaming now asks for confirmation (prevents killing a live stream by accident).
- New setting `audio` (default off = lowest latency): forwards phone audio; OBS: Application Audio Capture -> scrcpy.exe. UNTESTED.
Known by-design behaviours that could annoy: scrcpy syncs clipboard PC<->phone by default; clicking the mirror window taps the phone (use View only); auto-resume on re-plug (setting); window re-centers on rotation.

## Incomplete (later phases)
Phase 2 own input pipeline & touch; Phase 3 keymapping editor/overlays/profiles; Phase 4 macros; Phase 5 perf/diagnostics hardening; Phase 6 packaging. Sidebar entries for Keymapping/Macro/Profiles are intentionally disabled placeholders (no fake pages).

## Known risks / bugs (to confirm on hardware)
1. (Resolved in 1.1 by removing embedding; re-verify on hardware.)
2. scrcpy exits with code 0 when its window is closed by the user; the app treats that as a normal stop.
3. scrcpy/adb binaries are not bundled (no network in build env) — user must place them in tools/.
4. `QProcess.setCreateProcessArgumentsModifier` is wrapped in try/except; if unavailable a console may flash.

## NEXT EXACT STEP — Phase 2 (LIVE CONTROL)
First, on Windows: run `python main.py`, mirror the phone, report any Phase 1 bugs and fix them.
Then Phase 2 design (see CONTINUATION_PROMPT.md "Architecture decision"): Gaming Zone = scrcpy `--no-control` video window + a transparent frameless always-on-top Qt overlay window positioned over it (tracked via winembed.find_window_by_title / GetWindowRect) that captures keyboard/mouse and draws keymap buttons; add `gamingcc/control/` that speaks the scrcpy-server control protocol directly (second scrcpy-server instance with video=false audio=false control=true, unique scid), run main scrcpy as `--no-control` for video only; implement multi-pointer touch injection, key/mouse capture on the EmbedHost, input event queue, stuck-key cleanup, reconnection hardening.

## Commands
    pip install -r requirements.txt
    python main.py
    python -m unittest discover -s tests -v
