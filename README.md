# Gaming Control Center  (Phase 1 foundation)
Scrcpy-based live control of your REAL Android phone from a Windows PC. Not an emulator. No recording, no replay buffer, no background services.

CREDIT — ROSHAN.PY

## Requirements
- Windows 10/11, Python 3.10+ (64-bit), USB cable
- Phone: Developer options -> USB debugging ON
- scrcpy 2.0+ for Windows (includes adb): https://github.com/Genymobile/scrcpy/releases
  Extract it so that `tools/scrcpy/scrcpy.exe` and `tools/scrcpy/adb.exe` exist (see tools/README.md).
  Alternatively set paths in Performance Settings, or have adb/scrcpy on PATH.

## Run
    run.bat            (installs PySide6, starts the app)
    # or manually:
    pip install -r requirements.txt
    python main.py

## Test (no phone needed)
    python -m unittest discover -s tests -v

## Using Phase 1
1. Connect phone by USB, accept the authorization prompt.
2. Device Connection -> select phone -> Mirror Selected (or Dashboard -> Start Mirroring).
3. Live Zone opens the phone in its own clean window (Alt+F = fullscreen); with "View only" off, scrcpy's own mouse/keyboard control works.
4. Unplug/replug: the session stops cleanly and (if enabled) resumes automatically.
Streamer Mode: click "Open Streamer Window", then in OBS add Window Capture -> `[scrcpy.exe]: ROSHAN.PY`.
Diagnostics shows tool paths/versions and the full scrcpy/ADB log.

Roadmap: Phase 2 live control, 3 keymapping, 4 macros, 5 performance, 6 portable build. See PROJECT_STATUS.md.

## Publish to GitHub
    git init
    git add .
    git commit -m "Gaming Control Center phase 1"
    git branch -M main
    git remote add origin https://github.com/<you>/<repo>.git
    git push -u origin main
Every push builds a portable Windows folder (with scrcpy + adb bundled) as a downloadable Actions artifact.
Local build: `build.bat`. scrcpy and adb are Apache-2.0 licensed (Genymobile / Google); keep their licenses if you redistribute.
