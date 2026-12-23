from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

from app.database import get_session_cache, upsert_session_cache
from app.models.schemas import ContextSnapshotResponse, MessageItem
from app.services import agy_client
from app.services.session_service import get_transcript_path, set_live_sync_status
from app.services.transcript_parser import (
    extract_recent_raw_messages,
    extract_title_fallback,
    parse_transcript,
)

logger = logging.getLogger(__name__)

_SESSION_LOCKS: dict[str, asyncio.Lock] = {}


def _get_lock(session_id: str) -> asyncio.Lock:
    lock = _SESSION_LOCKS.get(session_id)
    if lock is None:
        lock = asyncio.Lock()
        _SESSION_LOCKS[session_id] = lock
    return lock


def _format_messages_for_summary(messages: list[MessageItem], max_chars: int = 11000) -> str:
    """Format messages into text, preserving the most recent turns if over budget."""
    lines: list[str] = []
    for m in messages:
        role_label = "USER" if m.role == "user" else "ASSISTANT"
        text = m.content.strip()
        if len(text) > 1200:
            text = text[:1200].rstrip() + " ...[truncated]"
        lines.append(f"[{m.step_index}] {role_label}: {text}")

    joined = "\n\n".join(lines)
    if len(joined) <= max_chars:
        return joined

    # Keep the tail (most recent context) with full fidelity
    kept: list[str] = []
    total = 0
    for block in reversed(lines):
        if total + len(block) + 2 > max_chars:
            break
        kept.append(block)
        total += len(block) + 2
    kept.reverse()
    omitted_count = len(lines) - len(kept)
    prefix = f"[... {omitted_count} earlier messages omitted for brevity ...]\n\n"
    return prefix + "\n\n".join(kept)


def _extract_vocabulary_hints(summary: str) -> str:
    """Extract technical vocabulary line from structured Context Snapshot."""
    match = re.search(
        r"(?:Vocabulary|Istilah Teknis|Technical Terms|Key Terms)\s*:\s*(.+)",
        summary,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).strip()[:400]
    # Fallback: extract backticked terms
    terms = re.findall(r"`([A-Za-z0-9_./:-]{2,40})`", summary)
    unique: list[str] = []
    for t in terms:
        if t not in unique:
            unique.append(t)
        if len(unique) >= 20:
            break
    return ", ".join(unique)


def _build_initial_summary_prompt(transcript_text: str) -> str:
    return f"""You are a technical note-taker building a compact Context Snapshot for a coding session.
Summarize the conversation below into this EXACT concise structure (max 220 words):

Goal: <main objective of the project/session>
Tech Stack: <languages, frameworks, tools, libraries>
Key Files: <important file paths, modules, or symbols mentioned>
Current Progress: <what is already done or verified>
Last Active Task: <the immediate latest topic or pending step>
Vocabulary: <comma-separated technical terms, file names, CLI commands, and identifiers>

Conversation transcript:
{transcript_text}"""


def _build_delta_summary_prompt(old_summary: str, delta_text: str) -> str:
    return f"""You are updating a coding session's Context Snapshot with ONLY new messages.
Update the snapshot cleanly, keeping still-relevant facts and replacing outdated progress/last task.
Keep the EXACT concise structure (max 220 words):

Goal: ...
Tech Stack: ...
Key Files: ...
Current Progress: ...
Last Active Task: ...
Vocabulary: <comma-separated technical terms, file names, CLI commands, and identifiers>

Current Context Snapshot:
{old_summary}

New Messages (delta):
{delta_text}"""


def get_cached_snapshot(session_id: str) -> ContextSnapshotResponse:
    transcript_path = get_transcript_path(session_id)
    cache = get_session_cache(session_id)
    all_msgs = parse_transcript(transcript_path, after_step_index=-1) if transcript_path.is_file() else []
    recent_msgs = extract_recent_raw_messages(transcript_path, count=2) if transcript_path.is_file() else []

    last_synced = int(cache["last_synced_msg_id"]) if cache else -1
    summary = str(cache.get("context_summary") or "") if cache else ""
    vocab = str(cache.get("vocabulary_hints") or "") if cache else ""
    title = str(cache.get("title") or "") if cache else ""
    if not title and transcript_path.is_file():
        title = extract_title_fallback(transcript_path)

    new_count = sum(1 for m in all_msgs if m.step_index > last_synced)
    if not summary:
        status = "unsynced"
    elif new_count > 0:
        status = "pending"
    else:
        status = "synced"

    return ContextSnapshotResponse(
        session_id=session_id,
        title=title or f"Session {session_id[:8]}",
        sync_status=status,
        last_synced_msg_id=last_synced,
        new_msg_count=new_count,
        context_summary=summary,
        vocabulary_hints=vocab,
        recent_messages=recent_msgs,
        updated_at=str(cache.get("updated_at") or "") if cache else "",
        tokens_saved_by_cache=(bool(summary) and new_count == 0),
    )


async def get_or_sync_context(
    session_id: str,
    model_id: str = "gemini-4-hydrogen-low",
    force_full: bool = False,
) -> ContextSnapshotResponse:
    """Sync session context incrementally (0 tokens when already up to date)."""
    lock = _get_lock(session_id)
    async with lock:
        transcript_path: Path = get_transcript_path(session_id)
        if not transcript_path.is_file():
            return ContextSnapshotResponse(
                session_id=session_id,
                sync_status="error",
                error=f"Transcript file not found for session {session_id}",
            )

        cache = get_session_cache(session_id)
        existing_summary = str(cache.get("context_summary") or "").strip() if cache else ""
        last_synced_id = int(cache["last_synced_msg_id"]) if cache else -1
        title = str(cache.get("title") or "").strip() if cache else ""
        if not title:
            title = extract_title_fallback(transcript_path)

        recent_msgs = extract_recent_raw_messages(transcript_path, count=2)

        # Determine whether full init or delta update is needed
        if force_full or not existing_summary:
            messages = parse_transcript(transcript_path, after_step_index=-1)
            if not messages:
                return ContextSnapshotResponse(
                    session_id=session_id,
                    title=title or f"Session {session_id[:8]}",
                    sync_status="synced",
                    last_synced_msg_id=-1,
                    new_msg_count=0,
                    context_summary="Empty session (no user/assistant messages yet).",
                    recent_messages=[],
                    tokens_saved_by_cache=True,
                )
            prompt = _build_initial_summary_prompt(_format_messages_for_summary(messages))
            latest_step = max(m.step_index for m in messages)
        else:
            delta_messages = parse_transcript(transcript_path, after_step_index=last_synced_id)
            if not delta_messages:
                # 0 new messages -> use cache (0 AI tokens spent!)
                return ContextSnapshotResponse(
                    session_id=session_id,
                    title=title or f"Session {session_id[:8]}",
                    sync_status="synced",
                    last_synced_msg_id=last_synced_id,
                    new_msg_count=0,
                    context_summary=existing_summary,
                    vocabulary_hints=str(cache.get("vocabulary_hints") or ""),
                    recent_messages=recent_msgs,
                    updated_at=str(cache.get("updated_at") or ""),
                    tokens_saved_by_cache=True,
                )
            prompt = _build_delta_summary_prompt(
                existing_summary,
                _format_messages_for_summary(delta_messages),
            )
            latest_step = max(m.step_index for m in delta_messages)

        set_live_sync_status(session_id, "updating")
        try:
            new_summary = await asyncio.to_thread(agy_client.invoke_prompt, model_id, prompt)
            if not new_summary:
                new_summary = existing_summary or "Context snapshot unavailable."
            vocab = _extract_vocabulary_hints(new_summary)
            upsert_session_cache(
                session_id=session_id,
                file_path=str(transcript_path),
                title=title,
                last_synced_msg_id=latest_step,
                context_summary=new_summary,
                vocabulary_hints=vocab,
            )
            set_live_sync_status(session_id, None)
            refreshed = get_session_cache(session_id)
            return ContextSnapshotResponse(
                session_id=session_id,
                title=title or f"Session {session_id[:8]}",
                sync_status="synced",
                last_synced_msg_id=latest_step,
                new_msg_count=0,
                context_summary=new_summary,
                vocabulary_hints=vocab,
                recent_messages=recent_msgs,
                updated_at=str(refreshed.get("updated_at") or "") if refreshed else "",
                tokens_saved_by_cache=False,
            )
        except Exception as exc:
            logger.exception("Failed to sync context for %s: %s", session_id, exc)
            set_live_sync_status(session_id, "error")
            return ContextSnapshotResponse(
                session_id=session_id,
                title=title or f"Session {session_id[:8]}",
                sync_status="error",
                last_synced_msg_id=last_synced_id,
                context_summary=existing_summary,
                vocabulary_hints=str(cache.get("vocabulary_hints") or "") if cache else "",
                recent_messages=recent_msgs,
                tokens_saved_by_cache=False,
                error=str(exc),
            )
