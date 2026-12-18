@echo off
cd /d "%~dp0"
set PYTHONPATH=src
start "" ".venv\Scripts\pythonw.exe" -m jarvis.hud.tray
