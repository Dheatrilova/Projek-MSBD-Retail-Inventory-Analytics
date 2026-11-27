@echo off
cd /d "%~dp0"

if not exist ".env" (
    echo File .env belum tersedia.
    pause
    exit /b 1
)

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m web_dashboard.server
) else (
    python -m web_dashboard.server
)

pause