@echo off
cd /d "C:\Users\Yuthikesh\JARVIS-AI"
set PYTHONPATH=src
start "" ".venv\Scripts\pythonw.exe" -m jarvis.main --hud
