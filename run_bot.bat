@echo off
cd /d "%~dp0"
if exist "%~dp0.venv\Scripts\python.exe" (
    start /min "" "%~dp0.venv\Scripts\python.exe" -m src.utils.bot_listener
) else (
    start /min "" python -m src.utils.bot_listener
)
