import asyncio
import sys
import time
from jarvis.automation.scheduler_engine import ProactiveEngine
from jarvis.brain.context.context_compactor import ConversationMemory
from jarvis.brain.llm.model_router import TieredBrain
from jarvis.core.configuration import settings
from jarvis.mcp_hub.host.mcp_client_manager import MCPClientManager
from jarvis.security.audit.audit_logger import AuditLogger
from jarvis.security.authorization.policy_engine import PolicyEngine

async def run_voice_loop(brain: TieredBrain, memory: ConversationMemory) -> None:
    from jarvis.voice.input.audio_io import FullDuplexAudio
    from jarvis.voice.stt.whisper_stt import WhisperSTT
    from jarvis.voice.tts.kokoro_tts import VoiceSynthesizer

    print("Initializing Full-Duplex Voice Pipeline (Whisper tiny.en + Edge Neural TTS)...")
    audio_io = FullDuplexAudio()
    stt = WhisperSTT("tiny.en")
    tts = VoiceSynthesizer(audio_io, voice="en-GB-RyanNeural")

    print("Calibrating room noise floor (stay quiet for 1 second)...")
    audio_io.calibrate_noise_floor()
    print("Ready. Speak naturally (say 'exit voice' to return to text mode).\n")

    while True:
        audio = await asyncio.to_thread(audio_io.listen_utterance)
        if audio is None:
            continue

        t0 = time.perf_counter()
        transcript = await asyncio.to_thread(stt.transcribe, audio)
        t_stt = time.perf_counter() - t0
        if not transcript:
            continue

        print(f"You (voice)> {transcript}")
        if transcript.lower().strip(".!?") in {"exit voice", "stop listening", "quit"}:
            print("Exiting voice mode.\n")
            break

        t1 = time.perf_counter()
        memory.add_user(transcript)
        reply = await brain.think(transcript, memory.messages)
        memory.add_assistant(reply)
        t_brain = time.perf_counter() - t1

        print(f"[Latency: STT={t_stt:.2f}s | Brain+Tool={t_brain:.2f}s]")
        print(f"\nJARVIS> {reply}\n")

        interrupted = await asyncio.to_thread(tts.speak, reply)
        if interrupted:
            print("[Barge-in detected — listening...]")

async def main() -> None:
    voice_mode = "--voice" in sys.argv
    permissions = settings.load_permissions()
    policy_engine = PolicyEngine(permissions)
    audit_logger = AuditLogger(settings.audit_log_path)
    mcp_manager = MCPClientManager(policy_engine, audit_logger)
    memory = ConversationMemory(max_turns=12)
    stop_event = asyncio.Event()
    watchdog_task = None

    print(f"Booting {settings.app_name} [{settings.environment}]...")
    try:
        await mcp_manager.connect_default_servers()
        brain = TieredBrain(settings, mcp_manager)
        proactive = ProactiveEngine()
        watchdog_task = asyncio.create_task(proactive.run_loop(stop_event))

        backend = f"Gemini ({settings.fast_model} / {settings.smart_model})" if brain.use_gemini else f"Ollama ({settings.ollama_model})"
        tools = await mcp_manager.list_tools()
        print(f"AI Brain: {backend}")
        print(f"Loaded MCP Tools ({len(tools)}): {[t['name'] for t in tools]}")
        print("Type your request, '/voice' for hands-free voice mode, or 'exit' to quit.\n")

        if voice_mode:
            await run_voice_loop(brain, memory)

        while True:
            user_input = (await asyncio.to_thread(input, "You> ")).strip()
            if not user_input:
                continue
            if user_input.lower() in {"exit", "quit"}:
                break
            if user_input.lower() == "/voice":
                await run_voice_loop(brain, memory)
                continue

            memory.add_user(user_input)
            reply = await brain.think(user_input, memory.messages)
            memory.add_assistant(reply)
            print(f"\nJARVIS> {reply}\n")
    finally:
        stop_event.set()
        if watchdog_task:
            watchdog_task.cancel()
        await mcp_manager.close()
        print("JARVIS shut down cleanly.")

if __name__ == "__main__":
    if "--hud" in sys.argv:
        from jarvis.hud.server import launch_hud
        launch_hud()
    else:
        asyncio.run(main())
