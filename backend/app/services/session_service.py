from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.config import get_brain_dir
from app.database import get_ignored_sessions, get_session_cache
from app.models.schemas import SessionInfo, SyncStatusType
from app.services import agy_client
from app.services.transcript_parser import (
    extract_title_fallback,
    get_transcript_stats,
    is_internal_pixa_transcript,
)

# In-memory live sync state updated by context_service
_LIVE_SYNC_STATUS: dict[str, SyncStatusType] = {}


def set_live_sync_status(session_id: str, status: SyncStatusType | None) -> None:
    if status is None:
        _LIVE_SYNC_STATUS.pop(session_id, None)
    else:
        _LIVE_SYNC_STATUS[session_id] = status


def get_transcript_path(session_id: str) -> Path:
    return get_brain_dir() / session_id / ".system_generated" / "logs" / "transcript.jsonl"


def list_sessions(limit: int = 50, include_cli_metadata: bool = True) -> list[SessionInfo]:
    brain_dir = get_brain_dir()
    if not brain_dir.is_dir():
        return []

    ignored = get_ignored_sessions()
    cli_meta = agy_client.list_conversations_cli() if include_cli_metadata else {}

    discovered: list[tuple[float, str, Path]] = []
    try:
        for entry in brain_dir.iterdir():
            if not entry.is_dir():
                continue
            sid = entry.name
            if sid in ignored:
                continue
            transcript = entry / ".system_generated" / "logs" / "transcript.jsonl"
            if not transcript.is_file():
                continue
            if is_internal_pixa_transcript(transcript):
                continue
            try:
                mtime = transcript.stat().st_mtime
            except OSError:
                continue
            discovered.append((mtime, sid, transcript))
    except OSError:
        return []

    # Sort newest modified first
    discovered.sort(key=lambda item: item[0], reverse=True)
    discovered = discovered[:limit]

    sessions: list[SessionInfo] = []
    for mtime, sid, transcript in discovered:
        meta = cli_meta.get(sid, {})
        cache = get_session_cache(sid)
        last_synced_id = int(cache["last_synced_msg_id"]) if cache else -1
        has_summary = bool(cache and str(cache.get("context_summary") or "").strip())

        title = str(meta.get("title") or "").strip()
        if not title and cache:
            title = str(cache.get("title") or "").strip()
        if not title:
            title = extract_title_fallback(transcript)
        if not title:
            title = f"Session {sid[:8]}"

        _, new_msg_count = get_transcript_stats(transcript, last_synced_id)

        live_status = _LIVE_SYNC_STATUS.get(sid)
        if live_status:
            sync_status: SyncStatusType = live_status
        elif not has_summary:
            sync_status = "unsynced"
        elif new_msg_count > 0:
            sync_status = "pending"
        else:
            sync_status = "synced"

        modified_iso = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
        sessions.append(
            SessionInfo(
                id=sid,
                title=title,
                file_path=str(transcript),
                modified_at=modified_iso,
                size=str(meta.get("size") or ""),
                status=str(meta.get("status") or "idle"),
                sync_status=sync_status,
                last_synced_msg_id=last_synced_id,
                new_msg_count=new_msg_count,
                has_summary=has_summary,
            )
        )

    return sessions
