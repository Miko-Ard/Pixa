from __future__ import annotations

import ctypes
import fnmatch
import gc
import logging
import os
import site
import sys
import threading
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

from app.database import get_all_settings, update_settings
from app.models.schemas import TranscribeResponse
from app.services.audio_service import normalize_audio

logger = logging.getLogger(__name__)

MODEL_REPO_MAP: dict[str, str] = {
    "small": "Systran/faster-whisper-small",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
}

MODEL_ALLOW_PATTERNS: list[str] = [
    "config.json",
    "preprocessor_config.json",
    "model.bin",
    "tokenizer.json",
    "vocabulary.*",
]


def get_hf_cache_dir() -> Path:
    """Resolve the Hugging Face Hub cache directory."""
    hub_env = os.environ.get("HF_HUB_CACHE", "").strip()
    if hub_env:
        return Path(hub_env)
    home_env = os.environ.get("HF_HOME", "").strip()
    if home_env:
        return Path(home_env) / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def is_model_downloaded(model_name: str) -> bool:
    """Return True if a faster-whisper model's model.bin exists in local HF cache."""
    repo_id = MODEL_REPO_MAP.get(model_name)
    if not repo_id:
        return False
    repo_dir = get_hf_cache_dir() / f"models--{repo_id.replace('/', '--')}"
    snapshots_dir = repo_dir / "snapshots"
    if not snapshots_dir.is_dir():
        return False
    for candidate in snapshots_dir.glob("*/model.bin"):
        try:
            if candidate.is_file() and candidate.stat().st_size > 0:
                return True
        except OSError:
            continue
    return False


def get_downloaded_models_map() -> dict[str, bool]:
    return {name: is_model_downloaded(name) for name in MODEL_REPO_MAP}


def _register_nvidia_dll_dirs() -> None:
    """Register pip-installed or PyInstaller-bundled nvidia/*/bin DLL directories on Windows."""
    if os.name != "nt":
        return
    try:
        roots: list[Path] = [Path(sp) for sp in site.getsitepackages()]
        if getattr(sys, "frozen", False):
            meipass = getattr(sys, "_MEIPASS", None)
            if meipass:
                roots.append(Path(meipass))
            roots.append(Path(sys.executable).parent)

        current_path = os.environ.get("PATH", "")
        candidate_dirs: list[Path] = []
        for root in roots:
            if not root.is_dir():
                continue
            nvidia_root = root / "nvidia"
            if nvidia_root.is_dir():
                candidate_dirs.extend(p for p in nvidia_root.glob("*/bin") if p.is_dir())
            if getattr(sys, "frozen", False):
                candidate_dirs.append(root)

        for bin_dir in candidate_dirs:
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
        self._downloading: bool = False
        self._download_model: str = ""
        self._download_stage: str = "idle"
        self._download_progress: float = 0.0
        self._downloaded_bytes: int = 0
        self._total_bytes: int = 0
        self._download_error: str | None = None

    def get_status(self) -> dict[str, Any]:
        downloaded_models = get_downloaded_models_map()
        configured_model = get_all_settings().get("whisper_model", "large-v3-turbo")
        with self._lock:
            active_model = self._model_name or configured_model
            return {
                "model": active_model,
                "device": self._device or "unloaded",
                "compute_type": self._compute_type or "unloaded",
                "loaded": self._model is not None,
                "loading": self._loading,
                "error": self._last_error,
                "downloaded_models": downloaded_models,
                "active_model_downloaded": bool(downloaded_models.get(active_model, False)),
                "downloading": self._downloading,
                "download_model": self._download_model,
                "download_stage": self._download_stage,
                "download_progress": round(self._download_progress, 1),
                "downloaded_bytes": self._downloaded_bytes,
                "total_bytes": self._total_bytes,
                "download_error": self._download_error,
            }

    def reset_download_state(self) -> None:
        with self._lock:
            if self._downloading:
                return
            self._download_stage = "idle"
            self._download_progress = 0.0
            self._downloaded_bytes = 0
            self._total_bytes = 0
            self._download_error = None
            self._download_model = ""

    def start_download_and_apply(self, model_name: str) -> dict[str, Any]:
        if model_name not in MODEL_REPO_MAP:
            raise ValueError(f"Model tidak dikenal: {model_name}")
        with self._lock:
            if self._downloading:
                return self._status_snapshot_locked()
            self._downloading = True
            self._download_model = model_name
            self._download_stage = "downloading"
            self._download_progress = 0.0
            self._downloaded_bytes = 0
            self._total_bytes = 0
            self._download_error = None
            snapshot = self._status_snapshot_locked()

        worker = threading.Thread(
            target=self._download_and_apply_worker,
            args=(model_name,),
            daemon=True,
        )
        worker.start()
        return snapshot

    def _status_snapshot_locked(self) -> dict[str, Any]:
        downloaded_models = get_downloaded_models_map()
        active_model = self._model_name or get_all_settings().get("whisper_model", "large-v3-turbo")
        return {
            "model": active_model,
            "device": self._device or "unloaded",
            "compute_type": self._compute_type or "unloaded",
            "loaded": self._model is not None,
            "loading": self._loading,
            "error": self._last_error,
            "downloaded_models": downloaded_models,
            "active_model_downloaded": bool(downloaded_models.get(active_model, False)),
            "downloading": self._downloading,
            "download_model": self._download_model,
            "download_stage": self._download_stage,
            "download_progress": round(self._download_progress, 1),
            "downloaded_bytes": self._downloaded_bytes,
            "total_bytes": self._total_bytes,
            "download_error": self._download_error,
        }

    def _download_and_apply_worker(self, model_name: str) -> None:
        repo_id = MODEL_REPO_MAP[model_name]
        try:
            import huggingface_hub
            from huggingface_hub import HfApi
            from huggingface_hub.utils import tqdm as hf_tqdm

            prefetched_total = 0
            try:
                info = HfApi().model_info(repo_id, files_metadata=True)
                for sib in getattr(info, "siblings", []) or []:
                    fname = str(getattr(sib, "rfilename", "") or "")
                    size = int(getattr(sib, "size", 0) or 0)
                    if size > 0 and any(fnmatch.fnmatch(fname, pat) for pat in MODEL_ALLOW_PATTERNS):
                        prefetched_total += size
            except Exception as exc:
                logger.debug("Could not prefetch model metadata for %s: %s", repo_id, exc)

            if prefetched_total > 0:
                with self._lock:
                    self._total_bytes = prefetched_total

            service = self
            bars_lock = threading.Lock()
            bars: dict[int, list[int]] = {}

            class _ProgressTqdm(hf_tqdm):  # type: ignore[misc,valid-type]
                def __init__(self, *args: Any, **kwargs: Any) -> None:
                    self._bar_id = id(self)
                    self._track = kwargs.get("unit") == "B"
                    super().__init__(*args, **kwargs)
                    if self._track:
                        with bars_lock:
                            bars[self._bar_id] = [int(self.n or 0), int(self.total or 0)]
                            self._sync()

                def display(self, msg: str | None = None, pos: int | None = None) -> bool:
                    return True

                def _sync(self) -> None:
                    done = sum(v[0] for v in bars.values())
                    seen_total = sum(v[1] for v in bars.values())
                    total = max(prefetched_total, seen_total)
                    pct = min(95.0, (done / total) * 95.0) if total > 0 else 0.0
                    with service._lock:
                        service._downloaded_bytes = done
                        if total > 0:
                            service._total_bytes = total
                        service._download_progress = max(service._download_progress, pct)

                def update(self, n: float | None = 1) -> bool | None:
                    res = super().update(n)
                    if self._track:
                        with bars_lock:
                            bars[self._bar_id] = [int(self.n or 0), int(self.total or 0)]
                            self._sync()
                    return res

                def close(self) -> None:
                    if self._track:
                        with bars_lock:
                            bars[self._bar_id] = [int(self.n or 0), int(self.total or 0)]
                            self._sync()
                    super().close()

            logger.info("Starting faster-whisper download: %s (%s)", model_name, repo_id)
            huggingface_hub.snapshot_download(
                repo_id,
                allow_patterns=MODEL_ALLOW_PATTERNS,
                tqdm_class=_ProgressTqdm,
            )

            with self._lock:
                self._download_stage = "loading"
                self._download_progress = max(self._download_progress, 96.0)

            update_settings({"whisper_model": model_name})
            self._ensure_model(model_name)

            with self._lock:
                self._downloading = False
                self._download_stage = "ready"
                self._download_progress = 100.0
                self._download_error = None
            logger.info("faster-whisper model '%s' downloaded & activated.", model_name)
        except Exception as exc:
            logger.warning("Model download/activation failed for '%s': %s", model_name, exc)
            with self._lock:
                self._downloading = False
                self._download_stage = "error"
                self._download_error = str(exc)

    def unload(self) -> None:
        with self._lock:
            self._model = None
            self._model_name = ""
            self._device = ""
            self._compute_type = ""
        gc.collect()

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

                self._model = None
                gc.collect()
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
            target_model = model_name or get_all_settings().get("whisper_model", "large-v3-turbo")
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
        target_model = model_name or get_all_settings().get("whisper_model", "large-v3-turbo")
        lang = _resolve_language(language)
        t0 = time.monotonic()

        audio_input: Any = str(audio_path)
        if audio_path.suffix.lower() == ".wav":
            with wave.open(str(audio_path), "rb") as wf:
                channels = wf.getnchannels()
                sampwidth = wf.getsampwidth()
                framerate = wf.getframerate()
                if sampwidth == 2 and framerate == 16000 and channels in (1, 2):
                    raw_bytes = wf.readframes(wf.getnframes())
                    audio_i16 = np.frombuffer(raw_bytes, dtype=np.int16)
                    if channels == 2:
                        audio_f32 = audio_i16.reshape(-1, 2).mean(axis=1).astype(np.float32) / 32768.0
                    else:
                        audio_f32 = audio_i16.astype(np.float32) / 32768.0
                    audio_input = normalize_audio(audio_f32)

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
