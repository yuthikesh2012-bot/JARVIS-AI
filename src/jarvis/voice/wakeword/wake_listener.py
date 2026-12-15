import asyncio
import threading
from typing import Callable, Optional
import numpy as np
import sounddevice as sd

class WakeWordListener:
    """Offline 'Hey Jarvis' wake-word detector using openwakeword (16 kHz frames)."""

    def __init__(self, threshold: float = 0.55):
        self.threshold = threshold
        self.enabled = False
        self.paused = False
        self._thread: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()
        self._model = None

    def _load_model(self) -> None:
        if self._model is None:
            from openwakeword.model import Model
            self._model = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")

    def start(self, loop: asyncio.AbstractEventLoop, on_wake: Callable[[], None]) -> None:
        if self._thread and self._thread.is_alive():
            self.enabled = True
            self.paused = False
            return

        self._load_model()
        self.enabled = True
        self.paused = False
        self._stop_flag.clear()
        self._thread = threading.Thread(
            target=self._run_stream,
            args=(loop, on_wake),
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self.enabled = False
        self._stop_flag.set()

    def _run_stream(self, loop: asyncio.AbstractEventLoop, on_wake: Callable[[], None]) -> None:
        dev_info = sd.query_devices(kind="input")
        native_rate = int(dev_info.get("default_samplerate", 16000))
        target_rate = 16000
        frame_samples_target = 1280  # 80 ms at 16 kHz
        blocksize = int(native_rate * 0.08)

        while not self._stop_flag.is_set():
            if not self.enabled or self.paused:
                threading.Event().wait(0.15)
                continue

            try:
                with sd.InputStream(samplerate=native_rate, channels=1, dtype="float32", blocksize=blocksize) as stream:
                    while not self._stop_flag.is_set() and self.enabled and not self.paused:
                        data, _ = stream.read(blocksize)
                        mono = data[:, 0]
                        if native_rate != target_rate:
                            idx = np.linspace(0, len(mono) - 1, frame_samples_target)
                            mono = np.interp(idx, np.arange(len(mono)), mono)
                        pcm16 = np.clip(mono * 32767.0, -32768, 32767).astype(np.int16)

                        preds = self._model.predict(pcm16)
                        score = max((v for k, v in preds.items() if "jarvis" in k.lower()), default=0.0)
                        if score >= self.threshold:
                            self._model.reset()
                            self.paused = True
                            loop.call_soon_threadsafe(on_wake)
                            break
            except Exception:
                threading.Event().wait(0.5)
