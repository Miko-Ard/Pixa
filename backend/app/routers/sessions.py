from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.models.schemas import ContextSnapshotResponse, MessageItem, SessionInfo, SyncRequest
from app.services.context_service import get_cached_snapshot, get_or_sync_context
from app.services.session_service import get_transcript_path, list_sessions
from app.services.transcript_parser import parse_transcript

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("", response_model=list[SessionInfo])
async def get_sessions(limit: int = Query(default=50, ge=1, le=200)) -> list[SessionInfo]:
    return list_sessions(limit=limit)


@router.get("/{session_id}/messages", response_model=list[MessageItem])
async def get_session_messages(
    session_id: str,
    after_step: int = Query(default=-1),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[MessageItem]:
    path = get_transcript_path(session_id)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Session transcript not found")
    msgs = parse_transcript(path, after_step_index=after_step)
    return msgs[-limit:]


@router.get("/{session_id}/context", response_model=ContextSnapshotResponse)
async def get_session_context(session_id: str) -> ContextSnapshotResponse:
    return get_cached_snapshot(session_id)


@router.post("/{session_id}/sync", response_model=ContextSnapshotResponse)
async def sync_session_context(session_id: str, body: SyncRequest) -> ContextSnapshotResponse:
    return await get_or_sync_context(
        session_id=session_id,
        model_id=body.model_id,
        force_full=body.force_full,
    )
