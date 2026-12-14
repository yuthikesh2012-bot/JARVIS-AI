import threading
import time
from typing import Optional
import numpy as np
import sounddevice as sd

WHISPER_RATE = 16000

def find_best_mic() -> Optional[int]:
    """Prefer MME/DirectSound Microphone Array (which uses Windows AGC) over Stereo Mix or raw WASAPI."""
    devices = sd.query_devices()
    hostapis = sd.query_hostapis()

    mme_idx = None
    wasapi_idx = None
    for idx, dev in enumerate(devices):
        if dev["max_input_channels"] <= 0:
            continue
        name = dev["name"].lower()
        if "stereo mix" in name or "pc speaker" in name or "mapper" in name:
            continue
        if "microphone array" in name or "microphone" in name:
            api_name = hostapis[dev["hostapi"]]["name"]
            if "MME" in api_name and mme_idx is None:
                mme_idx = idx
            elif "WASAPI" in api_name and wasapi_idx is None:
                wasapi_idx = idx

    return mme_idx if mme_idx is not None else wasapi_idx

def _resample_to_16k(audio: np.ndarray, orig_rate: int) -> np.ndarray:
    if orig_rate == WHISPER_RATE or len(audio) == 0:
        return audio.astype(np.float32)
    target_len = int(len(audio) * WHISPER_RATE / orig_rate)
    old_indices = np.linspace(0, len(audio) - 1, num=len(audio))
    new_indices = np.linspace(0, len(audio) - 1, num=target_len)
    return np.interp(new_indices, old_indices, audio).astype(np.float32)

class FullDuplexAudio:
    def __init__(self, device: Optional[int] = None, energy_threshold: float = 0.008, silence_duration: float = 0.9):
        self.device = device if device is not None else find_best_mic()
        self.energy_threshold = energy_threshold
        self.silence_duration = silence_duration
        self._stop_playback = threading.Event()
        self.is_speaking = False

        dev_idx = self.device if self.device is not None else sd.default.device[0]
        dev_info = sd.query_devices(dev_idx, "input")
        self.native_rate = int(dev_info.get("default_samplerate", 44100))
        print(f"[Audio] Selected input device #{dev_idx}: {dev_info['name']} ({self.native_rate} Hz)")

    def calibrate_noise_floor(self, duration: float = 0.8) -> None:
        recording = sd.rec(
            int(duration * self.native_rate),
            samplerate=self.native_rate,
            channels=1,
            dtype="float32",
            device=self.device,
        )
        sd.wait()
        rms = float(np.sqrt(np.mean(np.square(recording))))
        # Sweet spot: sensitive enough for normal speech (~0.008), above quiet room noise (~0.001)
        self.energy_threshold = min(0.025, max(0.0075, rms * 2.5))
        print(f"[Audio] Noise RMS={rms:.4f} -> Trigger threshold={self.energy_threshold:.4f}")

    def listen_utterance(self, max_seconds: float = 25.0) -> Optional[np.ndarray]:
        """Show live mic level and record speech until 1.6s of silence."""
        chunk_samples = int(self.native_rate * 0.1)
        pre_buffer = []
        frames = []
        consecutive_active = 0
        started = False
        silence_time = 0.0
        elapsed = 0.0

        with sd.InputStream(
            samplerate=self.native_rate,
            channels=1,
            dtype="float32",
            blocksize=chunk_samples,
            device=self.device,
        ) as stream:
            while elapsed < max_seconds:
                data, _ = stream.read(chunk_samples)
                rms = float(np.sqrt(np.mean(np.square(data))))
                elapsed += 0.1

                if not started:
                    # Live mic level indicator on the same line so you can see your voice register
                    bars = min(20, int((rms / max(self.energy_threshold, 0.001)) * 10))
                    meter = "#" * bars + "-" * (20 - bars)
                    print(f"\r[Listening |{meter}| rms={rms:.4f}]", end="", flush=True)

                    pre_buffer.append(data.copy())
                    if len(pre_buffer) > 4:
                        pre_buffer.pop(0)

                    if rms > self.energy_threshold:
                        consecutive_active += 1
                        if consecutive_active >= 2:
                            print("\n[Hearing speech...]", end="", flush=True)
                            started = True
                            frames.extend(pre_buffer)
                            silence_time = 0.0
                    else:
                        consecutive_active = 0
                else:
                    frames.append(data.copy())
                    if rms > self.energy_threshold:
                        silence_time = 0.0
                    else:
                        silence_time += 0.1
                        if silence_time >= self.silence_duration:
                            print(" [Processing]")
                            break

        if not started:
            print()
            return None
        raw_audio = np.concatenate(frames, axis=0).flatten()
        return _resample_to_16k(raw_audio, self.native_rate)

    def play_audio_interruptible(self, audio: np.ndarray, sample_rate: int = 24000) -> bool:
        self._stop_playback.clear()
        self.is_speaking = True
        interrupted = False

        def mic_barge_in_monitor() -> None:
            nonlocal interrupted
            chunk = int(self.native_rate * 0.1)
            consecutive_voice = 0
            try:
                with sd.InputStream(
                    samplerate=self.native_rate,
                    channels=1,
                    dtype="float32",
                    blocksize=chunk,
                    device=self.device,
                ) as stream:
                    while self.is_speaking and not self._stop_playback.is_set():
                        data, _ = stream.read(chunk)
                        rms = float(np.sqrt(np.mean(np.square(data))))
                        if rms > self.energy_threshold * 2.2:
                            consecutive_voice += 1
                            if consecutive_voice >= 3:
                                interrupted = True
                                self._stop_playback.set()
                                sd.stop()
                                break
                        else:
                            consecutive_voice = 0
            except Exception:
                pass

        monitor_thread = threading.Thread(target=mic_barge_in_monitor, daemon=True)
        monitor_thread.start()

        try:
            sd.play(audio, samplerate=sample_rate)
            deadline = time.time() + (len(audio) / sample_rate) + 0.08
            while time.time() < deadline:
                if self._stop_playback.is_set():
                    sd.stop()
                    break
                time.sleep(0.05)
        finally:
            self.is_speaking = False
            self._stop_playback.set()
            monitor_thread.join(timeout=0.3)

        return interrupted
