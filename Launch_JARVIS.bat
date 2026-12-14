@echo off
cd /d "%~dp0"
set PYTHONPATH=src
start "" /B ".venv\Scripts\pythonw.exe" -m jarvis.main --hud
