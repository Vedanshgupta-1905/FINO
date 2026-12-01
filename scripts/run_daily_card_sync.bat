@echo off
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\sync_card_catalog.py --online
) else (
    python scripts\sync_card_catalog.py --online
)
exit /b %errorlevel%
