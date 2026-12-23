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
        assert rs.json()["theme"] == "light"
        assert rs.json()["mascot_color"] == "#FF4FA3"
        assert rs.json()["mascot_eye_style"] == "kapsul"
        assert rs.json()["auto_startup"] is False
        assert rs.json()["monitor_index"] == 0
        assert rs.json()["mascot_type"] == "api"
        assert rs.json()["ui_style"] == "default"
        assert rs.json()["dock_side"] == "right"
        assert rs.json()["dock_y_percent"] == 50

        rm = client.get("/display/monitors")
        assert rm.status_code == 200
        assert isinstance(rm.json(), list)
        assert len(rm.json()) >= 1

        ru = client.put(
            "/settings",
            json={
                "prompt_style": "bug_report",
                "theme": "dark",
                "mascot_color": "#FF6B3D",
                "mascot_eye_style": "sipit",
                "mascot_type": "kucing",
                "ui_style": "liquid_glass",
                "dock_side": "left",
                "dock_y_percent": 25,
            },
        )
        assert ru.status_code == 200
        assert ru.json()["prompt_style"] == "bug_report"
        assert ru.json()["theme"] == "dark"
        assert ru.json()["mascot_color"] == "#FF6B3D"
        assert ru.json()["mascot_eye_style"] == "sipit"
        assert ru.json()["mascot_type"] == "kucing"
        assert ru.json()["ui_style"] == "liquid_glass"
        assert ru.json()["dock_side"] == "left"
        assert ru.json()["dock_y_percent"] == 25

        rh = client.get("/history")
        assert rh.status_code == 200
        assert rh.json() == []
