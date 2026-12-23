from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.database import get_all_settings, get_session_cache
from app.models.schemas import AudioLevelResponse, STTDownloadRequest, TranscribeResponse
from app.services.audio_service import list_input_devices, recorder
from app.services.stt_service import stt_service

router = APIRouter(tags=["audio-stt"])


@router.get("/audio/devices")
async def audio_devices() -> list[dict]:
    return list_input_devices()


@router.get("/audio/partial")
async def audio_partial(session_id: str = "") -> dict:
    snapshot = recorder.get_audio_snapshot()
    if snapshot is None:
        return {"text": "", "recording": recorder.is_recording}
    hint = _resolve_vocab_hint(session_id)
    text = await asyncio.to_thread(
        stt_service.transcribe_array,
        snapshot,
        None,
        hint,
        None,
        True,
    )
    return {"text": text, "recording": recorder.is_recording}


def _resolve_vocab_hint(session_id: str) -> str | None:
    settings = get_all_settings()
    if settings.get("use_vocab_hints", "true").lower() != "true":
        return None
    if not session_id:
        return None
    cache = get_session_cache(session_id)
    if not cache:
        return None
    hints = str(cache.get("vocabulary_hints") or "").strip()
    return hints or None


@router.get("/audio/level", response_model=AudioLevelResponse)
async def audio_level() -> AudioLevelResponse:
    recording, duration, levels = recorder.get_status()
    return AudioLevelResponse(recording=recording, duration_seconds=duration, levels=levels)


@router.post("/audio/start")
async def audio_start() -> dict[str, bool]:
    try:
        raw_mic = get_all_settings().get("mic_device_id", "").strip()
        device_index = int(raw_mic) if raw_mic.isdigit() else None
        recorder.start(device_index=device_index)
        return {"recording": True}
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/audio/stop", response_model=TranscribeResponse)
async def audio_stop(
    session_id: str = Form(default=""),
    model_name: str = Form(default=""),
    language: str = Form(default=""),
) -> TranscribeResponse:
    try:
        wav_path, _duration = recorder.stop()
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        hint = _resolve_vocab_hint(session_id)
        return await asyncio.to_thread(
            stt_service.transcribe,
            wav_path,
            model_name or None,
            hint,
            language or None,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal transkripsi: {exc}") from exc
    finally:
        wav_path.unlink(missing_ok=True)


@router.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_upload(
    file: UploadFile = File(...),
    session_id: str = Form(default=""),
    model_name: str = Form(default=""),
    language: str = Form(default=""),
) -> TranscribeResponse:
    suffix = Path(file.filename or "audio.wav").suffix or ".wav"
    tmp = tempfile.NamedTemporaryFile(suffix=suffix, prefix="pixa_up_", delete=False)
    tmp_path = Path(tmp.name)
    try:
        data = await file.read()
        tmp.write(data)
        tmp.close()
        hint = _resolve_vocab_hint(session_id)
        return await asyncio.to_thread(
            stt_service.transcribe,
            tmp_path,
            model_name or None,
            hint,
            language or None,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal transkripsi: {exc}") from exc
    finally:
        try:
            tmp.close()
        except Exception:
            pass
        tmp_path.unlink(missing_ok=True)


@router.get("/stt/status")
async def stt_status() -> dict:
    return stt_service.get_status()


@router.post("/stt/download")
async def stt_download(body: STTDownloadRequest) -> dict:
    try:
        return stt_service.start_download_and_apply(body.model_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/stt/download/dismiss")
async def stt_download_dismiss() -> dict:
    stt_service.reset_download_state()
    return stt_service.get_status()
