# J.A.R.V.I.S. — Autonomous Local & Cloud AI Assistant

Engineered by **Yuthikesh**.

## Architecture Overview
- **Tiered AI Brain:** Automatic routing between `gemini-3.5-flash-lite` and `gemini-4-hydrogen` with automatic `429`/`503` failover and offline Ollama fallback.
- **Model Context Protocol (MCP) Hub (21 Tools across 5 Servers):**
  - `system_server`: Live CPU, RAM, battery telemetry, and workspace file operations.
  - `memory_server`: Hybrid SQLite (`WAL` + `FTS5` + vector embeddings + knowledge graph) and RAG document indexing.
  - `os_web_server`: Windows UI Automation (`pywinauto` UIA) desktop control and DuckDuckGo web search/extraction.
  - `code_server`: Isolated `./data/workspace` code authoring, `-I` sandboxed Python execution, and risk-gated Git workflows.
  - `automation_server`: Persistent SQLite reminder/task scheduler and background system health watchdog.
- **Full-Duplex Voice Pipeline:** Native-rate audio capture with energy VAD, `faster-whisper` (`tiny.en`) STT, and parallel `edge-tts` (`en-GB-RyanNeural`) synthesis with barge-in interruption.
- **Tactical HUD:** Real-time FastAPI + WebSocket dark red-and-black glassmorphic desktop interface with interactive security approval modals.

## Quick Start
```powershell
$env:PYTHONPATH="src"
python -m jarvis.main          # CLI Mode
python -m jarvis.main --voice  # Full-Duplex Voice Mode
python -m jarvis.main --hud    # Standalone Tactical HUD Window
