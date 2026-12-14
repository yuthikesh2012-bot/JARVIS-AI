import asyncio
import io
import re
from typing import List, Tuple
import edge_tts
import numpy as np
import pyttsx3
import sounddevice as sd
import soundfile as sf
from jarvis.voice.input.audio_io import FullDuplexAudio

def _resample_audio(audio: np.ndarray, orig_rate: int, target_rate: int) -> np.ndarray:
    if orig_rate == target_rate or len(audio) == 0:
        return audio.astype(np.float32)
    target_len = int(len(audio) * target_rate / orig_rate)
    old_idx = np.linspace(0, len(audio) - 1, num=len(audio))
    new_idx = np.linspace(0, len(audio) - 1, num=target_len)
    return np.interp(new_idx, old_idx, audio).astype(np.float32)

class VoiceSynthesizer:
    def __init__(self, audio_io: FullDuplexAudio, voice: str = "en-GB-RyanNeural"):
        self.audio_io = audio_io
        self.voice = voice
        out_idx = sd.default.device[1]
        out_info = sd.query_devices(out_idx, "output")
        self.output_rate = int(out_info.get("default_samplerate", 48000))

    @staticmethod
    def _split_sentences(text: str) -> List[str]:
        clean = re.sub(r"[*`#_>-]+", " ", text)
        clean = " ".join(clean.split())
        parts = re.split(r"(?<=[.!?])\s+", clean)
        return [p.strip() for p in parts if p.strip()]

    async def _synthesize_one(self, sentence: str) -> Tuple[np.ndarray, int]:
        communicate = edge_tts.Communicate(sentence, self.voice, rate="+10%")
        mp3_bytes = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                mp3_bytes.extend(chunk["data"])
        data, sr = sf.read(io.BytesIO(bytes(mp3_bytes)), dtype="float32")
        if data.ndim > 1:
            data = np.mean(data, axis=1)
        return _resample_audio(data, sr, self.output_rate), self.output_rate

    async def _synthesize_all_parallel(self, sentences: List[str]) -> List[Tuple[np.ndarray, int]]:
        tasks = [self._synthesize_one(s) for s in sentences]
        return await asyncio.gather(*tasks)

    def speak(self, text: str) -> bool:
        """Synthesize all sentences concurrently so playback flows with zero gaps."""
        sentences = self._split_sentences(text)
        if not sentences:
            return False

        try:
            clips = asyncio.run(self._synthesize_all_parallel(sentences))
            for audio, sr in clips:
                interrupted = self.audio_io.play_audio_interruptible(audio, sample_rate=sr)
                if interrupted:
                    return True
            return False
        except Exception as exc:
            print(f"[TTS Fallback -> Windows SAPI: {exc}]")
            engine = pyttsx3.init()
            engine.say(" ".join(sentences))
            engine.runAndWait()
            return False
