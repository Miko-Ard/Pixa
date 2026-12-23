from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import INTERNAL_TASK_MARKER
from app.database import init_db
from app.services import context_service, session_service
from app.services.transcript_parser import (
    extract_recent_raw_messages,
    is_internal_pixa_transcript,
    parse_transcript,
)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    agy_home = tmp_path / "agy_home"
    brain_dir = agy_home / "brain"
    data_dir = tmp_path / "pixa_data"
    brain_dir.mkdir(parents=True)
    data_dir.mkdir(parents=True)

    monkeypatch.setenv("PIXA_AGY_HOME", str(agy_home))
    monkeypatch.setenv("PIXA_DATA_DIR", str(data_dir))
    monkeypatch.setenv("PIXA_DISABLE_WATCHER", "1")
    init_db()
    return {"agy_home": agy_home, "brain_dir": brain_dir, "data_dir": data_dir}


def test_parse_transcript_extracts_user_request_and_assistant(tmp_path: Path) -> None:
    transcript = tmp_path / "transcript.jsonl"
    _write_jsonl(
        transcript,
        [
            {
                "step_index": 0,
                "source": "USER_EXPLICIT",
                "type": "USER_INPUT",
                "content": "<USER_REQUEST>\nTolong refactor login.py\n</USER_REQUEST>\n<ADDITIONAL_METADATA>x</ADDITIONAL_METADATA>",
                "created_at": "2026-12-22T10:00:00Z",
            },
            {
                "step_index": 1,
                "source": "MODEL",
                "type": "PLANNER_RESPONSE",
                "content": "Siap, saya cek file login.py dulu.",
                "tool_calls": [{"name": "read_file"}, {"name": "edit_file"}],
                "created_at": "2026-12-22T10:00:05Z",
            },
            {
                "step_index": 2,
                "source": "MODEL",
                "type": "GENERIC",
                "content": "raw noisy stdout",
            },
        ],
    )

    msgs = parse_transcript(transcript)
    assert len(msgs) == 2
    assert msgs[0].role == "user"
    assert msgs[0].content == "Tolong refactor login.py"
    assert msgs[1].role == "assistant"
    assert "[Tools: read_file, edit_file]" in msgs[1].content

    delta = parse_transcript(transcript, after_step_index=0)
    assert len(delta) == 1
    assert delta[0].step_index == 1


def test_internal_pixa_transcript_filtered(isolated_env: dict[str, Path]) -> None:
    normal_sid = "11111111-1111-1111-1111-111111111111"
    internal_sid = "22222222-2222-2222-2222-222222222222"

    _write_jsonl(
        isolated_env["brain_dir"] / normal_sid / ".system_generated" / "logs" / "transcript.jsonl",
        [{"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "<USER_REQUEST>Normal chat</USER_REQUEST>"}],
    )
    internal_path = isolated_env["brain_dir"] / internal_sid / ".system_generated" / "logs" / "transcript.jsonl"
    _write_jsonl(
        internal_path,
        [{"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "content": f"<USER_REQUEST>{INTERNAL_TASK_MARKER} do summary</USER_REQUEST>"}],
    )

    assert is_internal_pixa_transcript(internal_path) is True
    sessions = session_service.list_sessions(include_cli_metadata=False)
    ids = [s.id for s in sessions]
    assert normal_sid in ids
    assert internal_sid not in ids


def test_incremental_context_summary_uses_cache_and_delta(
    isolated_env: dict[str, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sid = "33333333-3333-3333-3333-333333333333"
    tpath = isolated_env["brain_dir"] / sid / ".system_generated" / "logs" / "transcript.jsonl"
    _write_jsonl(
        tpath,
        [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "<USER_REQUEST>Build FastAPI app</USER_REQUEST>"},
            {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Created main.py"},
        ],
    )

    calls: list[str] = []

    def fake_invoke(model_id: str, prompt: str, timeout: int = 90) -> str:
        calls.append(prompt)
        return f"Goal: Test\nVocabulary: FastAPI, main.py (call {len(calls)})"

    monkeypatch.setattr(context_service.agy_client, "invoke_prompt", fake_invoke)

    # 1. Initial sync -> 1 AI call
    snap1 = asyncio.run(context_service.get_or_sync_context(sid, model_id="mock"))
    assert snap1.sync_status == "synced"
    assert snap1.tokens_saved_by_cache is False
    assert snap1.last_synced_msg_id == 1
    assert len(calls) == 1
    assert "FastAPI" in snap1.vocabulary_hints

    # 2. Second sync with no new messages -> 0 AI calls (cache hit!)
    snap2 = asyncio.run(context_service.get_or_sync_context(sid, model_id="mock"))
    assert snap2.tokens_saved_by_cache is True
    assert len(calls) == 1

    # 3. Append 1 new message -> delta sync (only new msg sent)
    _write_jsonl(
        tpath,
        [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "<USER_REQUEST>Build FastAPI app</USER_REQUEST>"},
            {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Created main.py"},
            {"step_index": 2, "source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "<USER_REQUEST>Add SQLite cache</USER_REQUEST>"},
        ],
    )
    snap3 = asyncio.run(context_service.get_or_sync_context(sid, model_id="mock"))
    assert snap3.tokens_saved_by_cache is False
    assert snap3.last_synced_msg_id == 2
    assert len(calls) == 2
    assert "Add SQLite cache" in calls[1]
    assert "New Messages (delta)" in calls[1]

    recent = extract_recent_raw_messages(tpath, count=2)
    assert len(recent) == 2
    assert recent[-1].step_index == 2


def test_fastapi_endpoints_basic(isolated_env: dict[str, Path]) -> None:
    from app.main import app

    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

        rs = client.get("/settings")
        assert rs.status_code == 200
        assert rs.json()["whisper_model"] == "large-v3-turbo"
        assert rs.json()["theme"] == "dark"
        assert rs.json()["mascot_color"] == "#000000"
        assert rs.json()["always_on_top"] is False
        assert rs.json()["mascot_eye_style"] == "kapsul"
        assert rs.json()["auto_startup"] is False
        assert rs.json()["monitor_index"] == 0
        assert rs.json()["mascot_type"] == "api"
        assert rs.json()["ui_style"] == "default"
        assert rs.json()["dock_side"] == "right"
        assert rs.json()["dock_y_percent"] == 50
        assert rs.json()["onboarding_completed"] is False

        rm = client.get("/display/monitors")
        assert rm.status_code == 200
        assert isinstance(rm.json(), list)
        assert len(rm.json()) >= 1

        ru = client.put(
            "/settings",
            json={
                "prompt_style": "bug_report",
                "theme": "light",
                "mascot_color": "#FF6B3D",
                "mascot_eye_style": "sipit",
                "mascot_type": "kucing",
                "ui_style": "liquid_glass",
                "dock_side": "left",
                "dock_y_percent": 25,
                "onboarding_completed": True,
            },
        )
        assert ru.status_code == 200
        assert ru.json()["prompt_style"] == "bug_report"
        assert ru.json()["theme"] == "light"
        assert ru.json()["mascot_color"] == "#FF6B3D"
        assert ru.json()["mascot_eye_style"] == "sipit"
        assert ru.json()["mascot_type"] == "kucing"
        assert ru.json()["ui_style"] == "liquid_glass"
        assert ru.json()["dock_side"] == "left"
        assert ru.json()["dock_y_percent"] == 25
        assert ru.json()["onboarding_completed"] is True

        # Invalid hex color falls back cleanly to #000000
        rbad = client.put("/settings", json={"mascot_color": "not-a-color"})
        assert rbad.status_code == 200
        assert rbad.json()["mascot_color"] == "#000000"

        # Path traversal attempts rejected with 400
        rt1 = client.get("/sessions/..%2Fsecret/context")
        assert rt1.status_code in (400, 404)
        rt2 = client.get("/sessions/bad..id/messages")
        assert rt2.status_code == 400

        rh = client.get("/history")
        assert rh.status_code == 200
        assert rh.json() == []


def test_stt_cache_detection_and_download_auto_apply(
    isolated_env: dict[str, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time
    from app.main import app
    from app.services import stt_service as stt_mod

    hf_cache = tmp_path / "hf_cache"
    hf_cache.mkdir(parents=True)
    monkeypatch.setenv("HF_HUB_CACHE", str(hf_cache))

    # Empty cache -> not downloaded
    assert stt_mod.is_model_downloaded("large-v3-turbo") is False
    assert stt_mod.is_model_downloaded("small") is False

    # Populate mock model.bin for large-v3-turbo
    snap_dir = hf_cache / "models--mobiuslabsgmbh--faster-whisper-large-v3-turbo" / "snapshots" / "rev1"
    snap_dir.mkdir(parents=True)
    (snap_dir / "model.bin").write_bytes(b"mock-weights")
    assert stt_mod.is_model_downloaded("large-v3-turbo") is True
    assert stt_mod.is_model_downloaded("small") is False

    # Mock snapshot_download and _ensure_model to test download + auto-apply flow
    import huggingface_hub

    def fake_snapshot_download(repo_id: str, allow_patterns=None, tqdm_class=None):  # noqa: ANN001
        if tqdm_class is not None:
            bar = tqdm_class(total=100, unit="B")
            bar.update(50)
            bar.update(50)
            bar.close()
        return str(snap_dir)

    monkeypatch.setattr(huggingface_hub, "snapshot_download", fake_snapshot_download)
    monkeypatch.setattr(
        stt_mod.stt_service,
        "_ensure_model",
        lambda name: (object(), "cpu", "int8"),
    )

    with TestClient(app) as client:
        st = client.get("/stt/status")
        assert st.status_code == 200
        body = st.json()
        assert body["downloaded_models"]["large-v3-turbo"] is True
        assert body["downloaded_models"]["small"] is False
        assert "downloading" in body
        assert "download_stage" in body
        assert "download_progress" in body

        # Invalid model name rejected with 422
        r_bad = client.post("/stt/download", json={"model_name": "invalid-model"})
        assert r_bad.status_code == 422

        # Trigger download for 'small' and wait briefly for worker thread
        r_dl = client.post("/stt/download", json={"model_name": "small"})
        assert r_dl.status_code == 200

        deadline = time.monotonic() + 5.0
        final_status = {}
        while time.monotonic() < deadline:
            final_status = client.get("/stt/status").json()
            if not final_status["downloading"]:
                break
            time.sleep(0.05)

        assert final_status["download_stage"] == "ready"
        assert final_status["download_progress"] == 100.0
        # Auto-apply updated active whisper_model in DB
        assert client.get("/settings").json()["whisper_model"] == "small"

        client.post("/stt/download/dismiss")
        assert client.get("/stt/status").json()["download_stage"] == "idle"


def test_normalize_audio_safety() -> None:
    import numpy as np
    from app.services.audio_service import normalize_audio

    empty = np.array([], dtype=np.float32)
    assert normalize_audio(empty).size == 0

    with_nan = np.array([0.0, np.nan, np.inf, -np.inf, 0.1], dtype=np.float32)
    cleaned = normalize_audio(with_nan)
    assert np.all(np.isfinite(cleaned))
    assert float(np.max(np.abs(cleaned))) > 0.1
