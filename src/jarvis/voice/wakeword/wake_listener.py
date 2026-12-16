import asyncio
import threading
import time
from typing import Callable, Optional
import numpy as np
import sounddevice as sd

class WakeWordListener:
    """Offline 'Hey Jarvis' wake-word detector using openwakeword (16 kHz frames)."""

    def __init__(self, threshold: float = 0.55):
        self.threshold = threshold
        self.enabled = False
        self.paused = False
        self.stream_active = threading.Event()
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

    def pause_and_wait(self, timeout: float = 1.0) -> None:
        """Pause wake listener and wait until the hardware mic stream is completely closed."""
        self.paused = True
        deadline = time.monotonic() + timeout
        while self.stream_active.is_set() and time.monotonic() < deadline:
            time.sleep(0.03)
        time.sleep(0.08)

    def stop(self) -> None:
        self.enabled = False
        self.paused = True
        self._stop_flag.set()

    def _run_stream(self, loop: asyncio.AbstractEventLoop, on_wake: Callable[[], None]) -> None:
        dev_info = sd.query_devices(kind="input")
        native_rate = int(dev_info.get("default_samplerate", 16000))
        target_rate = 16000
        frame_samples_target = 1280
        blocksize = int(native_rate * 0.08)

        while not self._stop_flag.is_set():
            if not self.enabled or self.paused:
                time.sleep(0.1)
                continue

            try:
                with sd.InputStream(samplerate=native_rate, channels=1, dtype="float32", blocksize=blocksize) as stream:
                    self.stream_active.set()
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
                time.sleep(0.4)
            finally:
                self.stream_active.clear()
