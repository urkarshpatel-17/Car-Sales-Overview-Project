@echo off
cd /d "%~dp0"

if not exist ".venv\Scripts\streamlit.exe" (
    echo Virtual environment not found. Setting up dependencies...
    python -m venv .venv
    ".venv\Scripts\pip.exe" install -r requirements.txt
)

echo Starting Car Sales Overview Dashboard...
echo Your browser will open automatically at http://localhost:8501
echo Keep this window open while using the dashboard. Press Ctrl+C or close this window to stop.
echo.

".venv\Scripts\streamlit.exe" run app.py
if errorlevel 1 (
    echo.
    echo Something went wrong. Press any key to close.
    pause >nul
)
