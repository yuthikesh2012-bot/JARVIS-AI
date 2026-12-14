import numpy as np
from faster_whisper import WhisperModel

class WhisperSTT:
    def __init__(self, model_size: str = "tiny.en"):
        self.model = WhisperModel(model_size, device="cpu", compute_type="int8")

    def transcribe(self, audio_16k: np.ndarray) -> str:
        segments, _ = self.model.transcribe(
            audio_16k,
            beam_size=1,
            language="en",
            vad_filter=False,
            condition_on_previous_text=False, initial_prompt="JARVIS, CPU, telemetry, memory, battery, Notepad, Chrome.",
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
