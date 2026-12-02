@echo off
REM Portable build: requires Python 3.10+ and tools\scrcpy\ populated.
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller --quiet
python -m unittest discover -s tests || exit /b 1
python -m PyInstaller --noconfirm --onedir --windowed --name GamingControlCenter main.py
if exist tools xcopy /E /I /Y tools dist\GamingControlCenter\tools >nul
echo Done: dist\GamingControlCenter\GamingControlCenter.exe
