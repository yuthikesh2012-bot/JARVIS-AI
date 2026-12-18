from jarvis.hud.biometric_api import router as biometric_router
from jarvis.hud.inspector_api import router as inspector_router
import sys
from pathlib import Path

if sys.stdout is None or sys.stderr is None:
    Path("logs").mkdir(exist_ok=True)
    _hud_log = open("logs/hud.log", "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _hud_log
    if sys.stderr is None:
        sys.stderr = _hud_log

import asyncio
import base64
import re
import subprocess
import traceback
import uuid
import webbrowser
from contextlib import asynccontextmanager
from typing import Any, Dict
import edge_tts
import psutil
import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel

VAULT_DIR = Path("./data/knowledge_vault").resolve()
VAULT_DIR.mkdir(parents=True, exist_ok=True)


class VaultUploadRequest(BaseModel):
    filename: str
    content_b64: str
from jarvis.automation.scheduler_engine import ProactiveEngine
from jarvis.brain.context.context_compactor import ConversationMemory
from jarvis.brain.llm.model_router import TieredBrain
from jarvis.core.configuration import settings
from jarvis.mcp_hub.host.mcp_client_manager import MCPClientManager
from jarvis.security.audit.audit_logger import AuditLogger
from jarvis.security.authorization.policy_engine import PolicyEngine
from jarvis.voice.wakeword.wake_listener import WakeWordListener

STATIC_DIR = Path(__file__).parent / "static"

def _open_standalone_hud(url: str) -> None:
    try:
        subprocess.Popen(["cmd", "/c", "start", "msedge", f"--app={url}"], shell=False)
    except Exception:
        webbrowser.open(url)

async def _synthesize_mp3_b64(text: str, voice: str = "en-GB-RyanNeural") -> str:
    clean = re.sub(r"[*`#_>-]+", " ", text).strip()
    if not clean:
        return ""
    communicate = edge_tts.Communicate(clean, voice)
    chunks = bytearray()
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.extend(chunk["data"])
    return base64.b64encode(bytes(chunks)).decode("ascii")

class HUDController:
    def __init__(self) -> None:
        self.permissions = settings.load_permissions()
        self.policy_engine = PolicyEngine(self.permissions)
        self.audit_logger = AuditLogger(settings.audit_log_path)
        self.mcp_manager = MCPClientManager(self.policy_engine, self.audit_logger)
        self.memory = ConversationMemory(max_turns=16)
        self.brain: TieredBrain | None = None
        self.active_ws: WebSocket | None = None
        self.pending_approvals: Dict[str, asyncio.Future[bool]] = {}
        self.stop_event = asyncio.Event()
        self.bg_tasks: list[asyncio.Task] = []
        self._audio_io = None
        self._stt = None
        self.wake_listener = WakeWordListener(threshold=0.55)
        self._voice_turn_active = False

    def _ensure_stt_pipeline(self):
        if self._audio_io is None:
            from jarvis.voice.input.audio_io import FullDuplexAudio
            from jarvis.voice.stt.whisper_stt import WhisperSTT

            self._audio_io = FullDuplexAudio()
            self._audio_io.calibrate_noise_floor(duration=0.6)
            self._stt = WhisperSTT("tiny.en")

    def trigger_wake_turn(self) -> None:
        if self.active_ws is not None and not self._voice_turn_active and self.brain is not None:
            asyncio.create_task(_handle_voice_turn(self.active_ws, from_wake=True))

    async def web_approval_callback(self, tool_name: str, arguments: Dict[str, Any], risk: str) -> bool:
        if self.active_ws is None:
            return False
        req_id = str(uuid.uuid4())
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[bool] = loop.create_future()
        self.pending_approvals[req_id] = fut
        await self.active_ws.send_json(
            {"type": "approval_request", "id": req_id, "tool": tool_name, "args": arguments, "risk": risk}
        )
        try:
            return await asyncio.wait_for(fut, timeout=60.0)
        except asyncio.TimeoutError:
            return False
        finally:
            self.pending_approvals.pop(req_id, None)

    async def telemetry_loop(self) -> None:
        while not self.stop_event.is_set():
            if self.active_ws is not None:
                try:
                    batt = psutil.sensors_battery()
                    await self.active_ws.send_json(
                        {
                            "type": "telemetry",
                            "cpu": round(psutil.cpu_percent(interval=None), 1),
                            "ram": round(psutil.virtual_memory().percent, 1),
                            "battery": batt.percent if batt else None,
                        }
                    )
                except Exception:
                    pass
            await asyncio.sleep(2.0)

    async def proactive_ws_loop(self) -> None:
        engine = ProactiveEngine()
        while not self.stop_event.is_set():
            if self.active_ws is not None:
                try:
                    for task in engine._poll_due_tasks():
                        await self.active_ws.send_json(
                            {"type": "proactive", "text": f"[TRIGGER #{task['id']}] {task['title']}: {task['action_prompt']}"}
                        )
                    for alert in engine._check_vitals():
                        await self.active_ws.send_json({"type": "proactive", "text": f"[WATCHDOG] {alert}"})
                except Exception:
                    pass
            await asyncio.sleep(5.0)

controller = HUDController()
HUD_URL = "http://127.0.0.1:8765"

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        controller.policy_engine.approval_callback = controller.web_approval_callback
        await controller.mcp_manager.connect_default_servers()
        controller.brain = TieredBrain(settings, controller.mcp_manager)
        controller.bg_tasks = [
            asyncio.create_task(controller.telemetry_loop()),
            asyncio.create_task(controller.proactive_ws_loop()),
        ]
        tools = await controller.mcp_manager.list_tools()
        print(f"[HUD] Connected {len(tools)} MCP tools. Launching standalone window at {HUD_URL}...")
        asyncio.get_running_loop().call_later(0.15, _open_standalone_hud, HUD_URL)
    except Exception:
        traceback.print_exc()
        raise
    yield
    controller.wake_listener.stop()
    controller.stop_event.set()
    for t in controller.bg_tasks:
        t.cancel()
    await controller.mcp_manager.close()

app = FastAPI(title="J.A.R.V.I.S. HUD", lifespan=lifespan)
app.include_router(inspector_router)
app.include_router(biometric_router)

@app.get("/")
async def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/vault/files")
async def list_vault_files():
    files = []
    for p in sorted(VAULT_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.is_file():
            files.append({"name": p.name, "size_kb": round(p.stat().st_size / 1024, 1)})
    return {"files": files}


@app.post("/api/vault/upload")
async def upload_vault_file(payload: VaultUploadRequest):
    safe_name = Path(payload.filename).name
    if not safe_name:
        raise HTTPException(status_code=400, detail="Invalid filename.")
    ext = Path(safe_name).suffix.lower()
    if ext not in {".txt", ".md", ".py", ".json", ".csv", ".pdf", ".log"}:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    raw_bytes = base64.b64decode(payload.content_b64)
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 5 MB limit.")

    target = VAULT_DIR / safe_name
    target.write_bytes(raw_bytes)

    ingest_status = "Saved to Knowledge Vault."
    try:
        res = await controller.mcp_manager.call_tool("ingest_document", {"file_path": str(target)})
        ingest_status = str(res)
    except Exception as exc:
        ingest_status = f"Saved to vault (index note: {exc})"

    return {"status": "ok", "filename": safe_name, "detail": ingest_status}

@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    controller.active_ws = ws
    try:
        while True:
            msg = await ws.receive_json()
            mtype = msg.get("type")
            if mtype == "chat" and controller.brain is not None:
                text = msg.get("text", "").strip()
                speak = bool(msg.get("speak", True))
                if text:
                    controller.memory.add_user(text)
                    asyncio.create_task(_handle_chat(ws, text, speak_reply=speak))
            elif mtype == "voice_turn" and controller.brain is not None:
                if not controller._voice_turn_active:
                    asyncio.create_task(_handle_voice_turn(ws, from_wake=False))
            elif mtype == "toggle_wake":
                enable = bool(msg.get("enabled", False))
                if enable:
                    loop = asyncio.get_running_loop()
                    await asyncio.to_thread(controller.wake_listener.start, loop, controller.trigger_wake_turn)
                    await ws.send_json({"type": "wake_status", "enabled": True})
                else:
                    controller.wake_listener.stop()
                    await ws.send_json({"type": "wake_status", "enabled": False})
            elif mtype == "approval_response":
                fut = controller.pending_approvals.get(msg.get("id", ""))
                if fut and not fut.done():
                    fut.set_result(bool(msg.get("approved", False)))
    except WebSocketDisconnect:
        controller.wake_listener.stop()
        if controller.active_ws is ws:
            controller.active_ws = None

async def _handle_voice_turn(ws: WebSocket, from_wake: bool = False) -> None:
    controller._voice_turn_active = True
    await asyncio.to_thread(controller.wake_listener.pause_and_wait)
    try:
        if from_wake:
            await ws.send_json({"type": "proactive", "text": "[WAKE WORD] 'Hey Jarvis' detected — listening..."})
        await ws.send_json({"type": "voice_status", "state": "listening"})
        await asyncio.to_thread(controller._ensure_stt_pipeline)
        audio = await asyncio.to_thread(controller._audio_io.listen_utterance)
        if audio is None:
            await ws.send_json({"type": "voice_status", "state": "idle", "error": "No speech detected after trigger."})
            return

        await ws.send_json({"type": "voice_status", "state": "transcribing"})
        transcript = await asyncio.to_thread(controller._stt.transcribe, audio)
        if not transcript:
            await ws.send_json({"type": "voice_status", "state": "idle", "error": "Could not transcribe audio clearly."})
            return

        await ws.send_json({"type": "user_transcript", "text": transcript})
        controller.memory.add_user(transcript)
        await _handle_chat(ws, transcript, speak_reply=True)
    except Exception as exc:
        await ws.send_json({"type": "voice_status", "state": "idle", "error": f"Voice error: {exc}"})
    finally:
        controller._voice_turn_active = False
        if controller.wake_listener.enabled:
            controller.wake_listener.paused = False

async def _handle_chat(ws: WebSocket, text: str, speak_reply: bool = True) -> None:
    assert controller.brain is not None
    try:
        reply = await controller.brain.think(text, controller.memory.messages)
    except Exception as exc:
        reply = f"System notice: encountered a transient error ({exc}). Please retry."
    controller.memory.add_assistant(reply)

    audio_b64 = ""
    if speak_reply:
        try:
            audio_b64 = await _synthesize_mp3_b64(reply)
        except Exception as tts_exc:
            print(f"[HUD TTS] Warning: {tts_exc}")

    await ws.send_json({"type": "reply", "text": reply, "audio_b64": audio_b64})
    await ws.send_json({"type": "voice_status", "state": "idle"})

def launch_hud(host: str = "127.0.0.1", port: int = 8765) -> None:
    global HUD_URL
    HUD_URL = f"http://{host}:{port}"
    print(f"Starting J.A.R.V.I.S. Tactical HUD server on {HUD_URL}...")
    uvicorn.run(app, host=host, port=port, log_level="info")




