from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.config import INTERNAL_TASK_MARKER
from app.models.schemas import MessageItem

_USER_REQUEST_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)


def _extract_user_text(raw_content: str) -> str:
    match = _USER_REQUEST_RE.search(raw_content)
    if match:
        return match.group(1).strip()
    return raw_content.strip()


def _summarize_tool_calls(tool_calls: Any) -> str:
    if not isinstance(tool_calls, list) or not tool_calls:
        return ""
    names: list[str] = []
    for tc in tool_calls:
        if not isinstance(tc, dict):
            continue
        name = str(tc.get("name") or "").strip()
        if name and name not in names:
            names.append(name)
    if not names:
        return ""
    return f"[Tools: {', '.join(names[:8])}]"


def is_internal_pixa_transcript(path: Path) -> bool:
    """Return True if the first USER_INPUT contains the Pixa internal marker."""
    if not path.is_file():
        return False
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            for i, line in enumerate(f):
                if i > 20:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if row.get("source") == "USER_EXPLICIT" and row.get("type") == "USER_INPUT":
                    content = str(row.get("content") or "")
                    return INTERNAL_TASK_MARKER in content
    except OSError:
        return False
    return False


def parse_transcript(path: Path, after_step_index: int = -1) -> list[MessageItem]:
    """Parse meaningful USER_INPUT and PLANNER_RESPONSE messages from transcript.jsonl."""
    if not path.is_file():
        return []

    messages: list[MessageItem] = []
    try:
        with path.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue

                step_index = row.get("step_index")
                if not isinstance(step_index, int) or step_index <= after_step_index:
                    continue

                source = row.get("source")
                msg_type = row.get("type")
                created_at = str(row.get("created_at") or "")

                if source == "USER_EXPLICIT" and msg_type == "USER_INPUT":
                    text = _extract_user_text(str(row.get("content") or ""))
                    if text and INTERNAL_TASK_MARKER not in text:
                        messages.append(
                            MessageItem(
                                step_index=step_index,
                                role="user",
                                content=text,
                                created_at=created_at,
                            )
                        )
                elif source == "MODEL" and msg_type == "PLANNER_RESPONSE":
                    text = str(row.get("content") or "").strip()
                    tool_summary = _summarize_tool_calls(row.get("tool_calls"))
                    combined = "\n".join(part for part in (text, tool_summary) if part).strip()
                    if combined:
                        messages.append(
                            MessageItem(
                                step_index=step_index,
                                role="assistant",
                                content=combined,
                                created_at=created_at,
                            )
                        )
    except OSError:
        return []

    return messages


def get_transcript_stats(path: Path, last_synced_msg_id: int = -1) -> tuple[int, int]:
    """Return (latest_step_index, count_of_new_messages_after_last_synced)."""
    msgs = parse_transcript(path, after_step_index=-1)
    if not msgs:
        return -1, 0
    latest = max(m.step_index for m in msgs)
    new_count = sum(1 for m in msgs if m.step_index > last_synced_msg_id)
    return latest, new_count


def extract_recent_raw_messages(path: Path, count: int = 2, max_chars: int = 1500) -> list[MessageItem]:
    """Return the last N meaningful user/assistant messages, each truncated safely."""
    msgs = parse_transcript(path, after_step_index=-1)
    if not msgs:
        return []
    recent = msgs[-count:]
    clipped: list[MessageItem] = []
    for m in recent:
        content = m.content
        if len(content) > max_chars:
            content = content[:max_chars].rstrip() + " ...[truncated]"
        clipped.append(
            MessageItem(
                step_index=m.step_index,
                role=m.role,
                content=content,
                created_at=m.created_at,
            )
        )
    return clipped


def extract_title_fallback(path: Path) -> str:
    """Derive a compact fallback session title from the first user prompt."""
    msgs = parse_transcript(path, after_step_index=-1)
    for m in msgs:
        if m.role == "user" and m.content.strip():
            first_line = m.content.strip().splitlines()[0].strip()
            if len(first_line) > 58:
                return first_line[:55].rstrip() + "..."
            return first_line
    return ""
