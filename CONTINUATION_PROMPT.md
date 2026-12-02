# CONTINUATION PROMPT — paste into a new Claude session (attach the project ZIP / folder)

You are a senior Windows desktop engineer, ADB/scrcpy specialist and input-system architect. Continue the project "Gaming Control Center" (developer credit, must stay exactly: `CREDIT — ROSHAN.PY`, shown in footer + About + startup log; never remove or change).

## What the app is
A lightweight Windows app that mirrors a REAL Android phone (USB/ADB) using scrcpy, shown live in a clean native scrcpy window, controlled by PC keyboard/mouse, with an emulator-style keymapping editor (WASD, mouse aim, multi-touch, swipes, long-press, drag, resolution-independent layouts, profiles import/export), lightweight macros (record/playback/pause/stop/emergency stop, timing edit, per-profile), performance settings, diagnostics. NOT an emulator. Explicitly EXCLUDED: replay buffer/instant replay/recording/background encoding/history/unneeded services. No unattended automation, anti-cheat bypass or stealth automation. Top priority: minimum input latency, low CPU/RAM, low-end PC support, no root.

## Stack
Python 3.10+, PySide6, ctypes Win32, scrcpy >= 2.0 subprocess, adb subprocess. Windows-only for runtime; core logic is Qt-free where possible and unit-tested.

## Existing files (Phase 1 — see FILE_MANIFEST.md)
main.py, run.bat, requirements.txt, README.md, tools/README.md, tests/test_core.py,
gamingcc/{__init__,settings,adb,scrcpy_args,winembed,scrcpy_session,device_monitor}.py,
gamingcc/ui/{__init__,theme,main_window}.py

## Implemented
Device detection/polling, tool detection, scrcpy session lifecycle (standalone window; embedding was tried and removed in 1.1 because it rendered tiny/zoomed), disconnect/auto-resume, Performance Settings (wired to scrcpy args), Diagnostics log, dark UI, credit. Currently scrcpy runs WITH its built-in control (basic mouse/keyboard works via scrcpy itself) unless "View only".

## Tested
Unit tests pass (python -m unittest discover -s tests -v). GUI/scrcpy/embedding/device flows have NOT been tested on Windows+phone — treat as unverified; ask the user for results/logs (Diagnostics -> Copy Log).

## Do not rewrite unnecessarily
adb.py, scrcpy_args.py, settings.py, winembed.py, device_monitor.py, theme.py. Extend main_window.py surgically (it holds page builders and session/device glue). Keep tests green and add tests for every new pure-Python module.

## Architecture decision for Phase 2+ (important)
scrcpy's CLI cannot do custom multi-touch keymapping. Plan: keep scrcpy for VIDEO ONLY (`--no-control`, hardware-decoded by SDL, no Python frame copies), and add `gamingcc/control/` implementing the scrcpy-server control protocol in Python: push/start a second scrcpy-server instance with `video=false audio=false control=true` and its own `scid`, forward a local socket via `adb forward`, then send INJECT_TOUCH_EVENT (pointer ids, pressure, action down/move/up), INJECT_KEYCODE, INJECT_SCROLL_EVENT, BACK_OR_SCREEN_ON etc. Check the protocol of the installed scrcpy version (server version string must match the client arg). Capture keyboard/mouse on the transparent overlay window (Qt events or Raw Input); coordinates are normalized (0..1) and mapped to device resolution so layouts are resolution-independent. Mouse-aim/camera = relative-motion captured with cursor lock, emitted as a dedicated pointer. Always release all pointers on focus loss/disconnect/emergency-stop hotkey (global, via RegisterHotKey). Fallback if the dual-server approach proves unreliable: single scrcpy-server instance with video+control and a decoded-frame renderer (PyAV/OpenGL) — higher cost, avoid unless needed.

## Product shape (user's request)
Two zones: LIVE ZONE = only a clean screen mirror, nothing drawn on it. GAMING ZONE = BlueStacks-style: keymapping overlay on the live screen (WASD, mouse aim, tap/swipe/long-press/drag, multi-touch, profiles per game, sensitivity, macros, hotkeys). BlueStacks features that need an emulator (multi-instance, eco mode, app store, Android settings) do NOT apply: the game runs on the real phone. User writes Hinglish; reply in the same style.
Phase 2 overlay plan: Gaming Zone starts scrcpy `--no-control` and a transparent frameless always-on-top Qt window that follows the scrcpy window rectangle, captures input and draws the keymap; input goes through the custom control channel below.

## Phases
1 Foundation ✔ (needs hardware verification) · 2 Live control · 3 Keymapping editor/overlays/profiles · 4 Macro studio · 5 Performance & reliability · 6 Portable build (PyInstaller, bundle scrcpy/adb, scripts, README, release folder).

## NEXT STEP
1) Ask the user whether Phase 1 runs on their PC; fix reported issues. 2) Begin Phase 2 as per PROJECT_STATUS.md "NEXT EXACT STEP".

## Build / run / test
    pip install -r requirements.txt
    python main.py
    python -m unittest discover -s tests -v
User must place scrcpy (includes adb) in tools/scrcpy/ (see tools/README.md).

## Working rules
Phased delivery; real files only; complete files, no snippets; no fake buttons/TODO features; never claim testing without evidence (mark hardware-only items); before each phase ends and before context runs low: save all files, update PROJECT_STATUS.md, FILE_MANIFEST.md, this CONTINUATION_PROMPT.md, and create a checkpoint ZIP. Do not overclaim latency (no "zero latency").
