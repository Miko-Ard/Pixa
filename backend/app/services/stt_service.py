from __future__ import annotations

import ctypes
import logging
import os
import site
import threading
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

from app.database import get_all_settings
from app.models.schemas import TranscribeResponse
from app.services.audio_service import normalize_audio

logger = logging.getLogger(__name__)


def _register_nvidia_dll_dirs() -> None:
    """Register pip-installed nvidia/*/bin DLL directories on Windows if present."""
    if os.name != "nt":
        return
    try:
        current_path = os.environ.get("PATH", "")
        for sp in site.getsitepackages():
            nvidia_root = Path(sp) / "nvidia"
            if not nvidia_root.is_dir():
                continue
            for bin_dir in nvidia_root.glob("*/bin"):
                if bin_dir.is_dir():
                    bin_str = str(bin_dir)
                    if bin_str not in current_path:
                        current_path = f"{bin_str};{current_path}"
                    try:
                        os.add_dll_directory(bin_str)
                    except OSError:
                        pass
        os.environ["PATH"] = current_path
    except Exception:
        pass


def _cuda_libs_available() -> bool:
    """Return True if CUDA cuBLAS 12 runtime DLL is loadable on Windows."""
    if os.name != "nt":
        return True
    try:
        ctypes.WinDLL("cublas64_12.dll")
        return True
    except OSError:
        return False


def _resolve_language(language: str | None) -> str | None:
    raw = (language if language is not None else get_all_settings().get("language", "id")).strip().lower()
    if not raw or raw == "auto":
        return None
    return raw


class WhisperSTTService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._transcribe_lock = threading.Lock()
        self._model = None
        self._model_name: str = ""
        self._device: str = ""
        self._compute_type: str = ""
        self._loading: bool = False
        self._last_error: str | None = None

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "model": self._model_name or get_all_settings().get("whisper_model", "small"),
                "device": self._device or "unloaded",
                "compute_type": self._compute_type or "unloaded",
                "loaded": self._model is not None,
                "loading": self._loading,
                "error": self._last_error,
            }

    def unload(self) -> None:
        with self._lock:
            self._model = None
            self._model_name = ""
            self._device = ""
            self._compute_type = ""

    def _load_model_locked(self, model_name: str) -> None:
        from faster_whisper import WhisperModel
        import ctranslate2

        _register_nvidia_dll_dirs()
        self._loading = True
        self._last_error = None
        try:
            cuda_count = 0
            try:
                cuda_count = ctranslate2.get_cuda_device_count()
            except Exception:
                cuda_count = 0

            if cuda_count > 0 and _cuda_libs_available():
                try:
                    logger.info("Loading faster-whisper '%s' on CUDA (int8_float16)...", model_name)
                    self._model = WhisperModel(model_name, device="cuda", compute_type="int8_float16")
                    self._model_name = model_name
                    self._device = "cuda"
                    self._compute_type = "int8_float16"
                    return
                except Exception as exc:
                    logger.warning("CUDA load failed (%s); falling back to CPU INT8.", exc)
            elif cuda_count > 0:
                logger.warning("CUDA GPU detected, but cublas64_12.dll is not available; falling back to CPU INT8.")

            logger.info("Loading faster-whisper '%s' on CPU (int8)...", model_name)
            self._model = WhisperModel(model_name, device="cpu", compute_type="int8")
            self._model_name = model_name
            self._device = "cpu"
            self._compute_type = "int8"
        except Exception as exc:
            self._last_error = str(exc)
            raise
        finally:
            self._loading = False

    def _ensure_model(self, model_name: str):
        with self._lock:
            if self._model is None or self._model_name != model_name:
                self._load_model_locked(model_name)
            return self._model, self._device, self._compute_type

    def _run_model(self, target_model: str, audio_input: Any, kwargs: dict[str, Any]):
        model, device, compute_type = self._ensure_model(target_model)
        if model is None:
            raise RuntimeError("Whisper model gagal dimuat.")
        try:
            segments, info = model.transcribe(audio_input, **kwargs)
            return list(segments), info, device, compute_type
        except Exception as exc:
            if device != "cuda":
                raise
            logger.warning("CUDA transcription failed (%s); reloading '%s' on CPU INT8 and retrying.", exc, target_model)
            with self._lock:
                from faster_whisper import WhisperModel

                self._model = WhisperModel(target_model, device="cpu", compute_type="int8")
                self._model_name = target_model
                self._device = "cpu"
                self._compute_type = "int8"
                model = self._model
                device = self._device
                compute_type = self._compute_type
            segments, info = model.transcribe(audio_input, **kwargs)
            return list(segments), info, device, compute_type

    def transcribe_array(
        self,
        audio_f32: np.ndarray,
        model_name: str | None = None,
        initial_prompt: str | None = None,
        language: str | None = None,
        fast: bool = False,
    ) -> str:
        """Transcribe an in-memory 16kHz float32 audio buffer (used for live streaming preview)."""
        if not self._transcribe_lock.acquire(blocking=False):
            return ""
        try:
            target_model = model_name or get_all_settings().get("whisper_model", "small")
            lang = _resolve_language(language)
            kwargs: dict[str, Any] = {
                "beam_size": 1 if fast else 5,
                "vad_filter": False,
                "condition_on_previous_text": False,
            }
            if initial_prompt and initial_prompt.strip():
                kwargs["initial_prompt"] = initial_prompt.strip()[:400]
            if lang:
                kwargs["language"] = lang

            segment_list, _info, _dev, _ct = self._run_model(target_model, audio_f32, kwargs)
            return " ".join(seg.text.strip() for seg in segment_list if seg.text.strip()).strip()
        finally:
            self._transcribe_lock.release()

    def transcribe(
        self,
        audio_path: Path,
        model_name: str | None = None,
        initial_prompt: str | None = None,
        language: str | None = None,
    ) -> TranscribeResponse:
        target_model = model_name or get_all_settings().get("whisper_model", "small")
        lang = _resolve_language(language)
        t0 = time.monotonic()

        if audio_path.suffix.lower() == ".wav":
            with wave.open(str(audio_path), "rb") as wf:
                raw_bytes = wf.readframes(wf.getnframes())
                audio_i16 = np.frombuffer(raw_bytes, dtype=np.int16)
                audio_input: Any = normalize_audio(audio_i16.astype(np.float32) / 32768.0)
        else:
            audio_input = str(audio_path)

        kwargs: dict[str, Any] = {
            "beam_size": 5,
            "vad_filter": True,
            "vad_parameters": {"threshold": 0.35, "min_silence_duration_ms": 500},
        }
        if initial_prompt and initial_prompt.strip():
            kwargs["initial_prompt"] = initial_prompt.strip()[:400]
        if lang:
            kwargs["language"] = lang

        with self._transcribe_lock:
            segment_list, info, device, compute_type = self._run_model(target_model, audio_input, kwargs)

        text = " ".join(seg.text.strip() for seg in segment_list if seg.text.strip()).strip()
        processing_seconds = round(time.monotonic() - t0, 2)

        return TranscribeResponse(
            text=text,
            language=str(getattr(info, "language", "") or (lang or "")),
            duration_seconds=round(float(getattr(info, "duration", 0.0) or 0.0), 2),
            model=target_model,
            device=device,
            compute_type=compute_type,
            processing_seconds=processing_seconds,
        )


stt_service = WhisperSTTService()
