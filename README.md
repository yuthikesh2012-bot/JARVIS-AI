# J.A.R.V.I.S. ? Local/Cloud Autonomous AI Assistant

![CI](https://github.com/yuthikesh2012-bot/JARVIS-AI/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.13%2B-3776AB?logo=python&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-28%20Tools%20%7C%208%20Servers-ef4444)
![Tests](https://img.shields.io/badge/pytest-35%20passing-22c55e)

A production-grade, voice-enabled desktop AI assistant built with Python `asyncio`, Model Context Protocol (MCP), tiered Gemini + Ollama failover, hybrid SQLite RAG memory, and a dark red-and-black glassmorphic Tactical HUD.

## System Architecture

```mermaid
flowchart LR
    U[Voice / Wake Word / HUD] --> HUD[FastAPI + WebSocket HUD :8765]
    HUD --> BRAIN[TieredBrain: Gemini 4 / 3.5 Flash-Lite + Ollama Fallback]
    BRAIN --> GATE[Risk-Tiered Security Policy Gate]
    GATE --> MCP[MCPClientManager]
    MCP --> S1[system & memory RAG]
    MCP --> S2[os_web & code sandbox]
    MCP --> S3[automation & screen vision]
    MCP --> S4[iot serial & macro routines]
    MCP --> EXT[External YAML MCP Plugins]
```

## Core Capabilities

| Subsystem | Implementation |
| :--- | :--- |
| **Tiered AI Brain** | Google AI Studio (`gemini-4-hydrogen` / `gemini-3.5-flash-lite`) with automatic `503`/`429` failover, recursive JSON schema sanitization, and local Ollama fallback. |
| **MCP Tool Hub** | **28 tools across 8 internal servers** (`system`, `memory`, `os_web`, `code`, `automation`, `screen`, `iot`, `macro`) plus dynamic YAML loading for third-party MCP plugins (`config/external_mcp.yaml`). |
| **Security Governance** | Risk-tiered `PolicyEngine` (`low`, `medium`, `high`) requiring interactive HUD/CLI authorization before destructive commands, serial hardware writes, or macro execution. |
| **Hybrid Memory & RAG** | SQLite (`WAL` + `FTS5` + knowledge graph) with a drag-and-drop **Knowledge Vault** in the HUD for ingesting PDF, Markdown, TXT, Python, and CSV files. |
| **Full-Duplex Voice** | Offline `"Hey Jarvis"` wake-word detection (`openwakeword`), local `faster-whisper` STT, and streamed `edge-tts` (`en-GB-RyanNeural`) audio playback. |
| **Multimodal Vision** | On-demand desktop capture and analysis (`analyze_screen`) powered by Gemini Vision with automatic offline Ollama (`llama3.2-vision`) fallback. |
| **Hardware & Macros** | Arduino/COM serial bridge (`pyserial`), local HTTP IoT webhooks, and multi-step YAML workflow routines (`config/macros.yaml`). |

## Quick Start

```powershell
git clone https://github.com/yuthikesh2012-bot/JARVIS-AI.git
cd JARVIS-AI
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_google_ai_studio_key
FAST_MODEL=gemini-3.5-flash-lite
SMART_MODEL=gemini-4-hydrogen
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_VISION_MODEL=llama3.2-vision
```

Launch the Tactical HUD:

```powershell
$env:PYTHONPATH="src"
python -m jarvis.main --hud
```

## Running Tests

```powershell
$env:PYTHONPATH="src"
pytest -v
```

## Author
Created and maintained by **Kommoju Hemayuthikesh Babu (Yuthikesh)**.


