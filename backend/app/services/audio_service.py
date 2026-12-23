from __future__ import annotations

import logging
import tempfile
import threading
import time
import wave
from collections import deque
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
CHANNELS = 1
LEVEL_BARS = 24
MAX_RECORD_SECONDS = 300
MAX_FRAMES = int((SAMPLE_RATE * MAX_RECORD_SECONDS) / 1024) + 1


def list_input_devices() -> list[dict]:
    """Return available audio input devices (microphones)."""
    import sounddevice as sd

    devices: list[dict] = []
    try:
        default_input = sd.default.device[0] if isinstance(sd.default.device, (list, tuple)) else sd.default.device
        for idx, dev in enumerate(sd.query_devices()):
            if int(dev.get("max_input_channels", 0)) > 0:
                devices.append(
                    {
                        "id": str(idx),
                        "name": str(dev.get("name", f"Microphone {idx}")),
                        "is_default": (idx == default_input),
                    }
                )
    except Exception as exc:
        logger.warning("Failed to list input devices: %s", exc)
    return devices


def normalize_audio(audio_f32: np.ndarray) -> np.ndarray:
    """Gently boost quiet speech up to 0.75 peak without amplifying silent noise floor."""
    if audio_f32.size == 0:
        return audio_f32
    if not np.all(np.isfinite(audio_f32)):
        audio_f32 = np.nan_to_num(audio_f32, nan=0.0, posinf=0.0, neginf=0.0)
    peak = float(np.max(np.abs(audio_f32)))
    if 0.02 < peak < 0.5:
        gain = min(3.0, 0.75 / peak)
        audio_f32 = np.clip(audio_f32 * gain, -1.0, 1.0)
    return audio_f32


class AudioRecorder:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stream = None
        self._frames: list[np.ndarray] = []
        self._levels: deque[float] = deque([0.0] * LEVEL_BARS, maxlen=LEVEL_BARS)
        self._recording = False
        self._started_at = 0.0

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._recording

    def get_status(self) -> tuple[bool, float, list[float]]:
        with self._lock:
            duration = (time.monotonic() - self._started_at) if self._recording else 0.0
            levels = list(self._levels)
            return self._recording, round(duration, 2), levels

    def get_audio_snapshot(self) -> np.ndarray | None:
        """Return a normalized float32 copy of the audio recorded so far (for live preview)."""
        with self._lock:
            if not self._recording or not self._frames:
                return None
            frames_copy = list(self._frames)
        audio_i16 = np.concatenate(frames_copy, axis=0).reshape(-1)
        if audio_i16.size < SAMPLE_RATE // 2:  # < 0.5s
            return None
        audio_f32 = audio_i16.astype(np.float32) / 32768.0
        return normalize_audio(audio_f32)

    def _callback(self, indata, frames, time_info, status) -> None:  # noqa: ANN001
        if status:
            logger.debug("sounddevice status: %s", status)
        chunk = indata.copy()
        rms = float(np.sqrt(np.mean(np.square(chunk.astype(np.float32) / 32768.0))))
        normalized = min(1.0, rms * 10.0)
        with self._lock:
            if not self._recording:
                return
            if len(self._frames) < MAX_FRAMES:
                self._frames.append(chunk)
            self._levels.append(round(normalized, 3))

    def start(self, device_index: int | None = None) -> None:
        import sounddevice as sd

        with self._lock:
            if self._recording:
                return
            self._frames = []
            self._levels = deque([0.0] * LEVEL_BARS, maxlen=LEVEL_BARS)
            self._started_at = time.monotonic()
            self._recording = True

        try:
            stream = sd.InputStream(
                samplerate=SAMPLE_RATE,
                channels=CHANNELS,
                dtype="int16",
                blocksize=1024,
                device=device_index,
                callback=self._callback,
            )
            stream.start()
            with self._lock:
                self._stream = stream
        except Exception as exc:
            with self._lock:
                self._recording = False
                self._stream = None
            raise RuntimeError(
                f"Tidak dapat mengakses mikrofon. Pastikan mikrofon terhubung dan izin diaktifkan. ({exc})"
            ) from exc

    def stop(self) -> tuple[Path, float]:
        with self._lock:
            if not self._recording:
                raise RuntimeError("Tidak ada rekaman yang sedang berjalan.")
            stream = self._stream
            self._stream = None
            self._recording = False
            frames = self._frames
            self._frames = []
            duration = time.monotonic() - self._started_at
            self._levels = deque([0.0] * LEVEL_BARS, maxlen=LEVEL_BARS)

        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception as exc:
                logger.debug("Error closing audio stream: %s", exc)

        if not frames:
            raise RuntimeError("Rekaman audio kosong. Coba bicara lebih lama sebelum menekan Stop.")

        audio_data = np.concatenate(frames, axis=0)
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", prefix="pixa_rec_", delete=False)
        tmp_path = Path(tmp.name)
        tmp.close()

        with wave.open(str(tmp_path), "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)  # int16
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(audio_data.tobytes())

        actual_duration = len(audio_data) / float(SAMPLE_RATE)
        return tmp_path, round(max(duration, actual_duration), 2)

    def abort(self) -> None:
        """Safely stop and discard any active recording stream during shutdown."""
        with self._lock:
            stream = self._stream
            self._stream = None
            self._recording = False
            self._frames = []
            self._levels = deque([0.0] * LEVEL_BARS, maxlen=LEVEL_BARS)
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception as exc:
                logger.debug("Error aborting audio stream: %s", exc)


recorder = AudioRecorder()
