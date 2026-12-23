from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_db_path

DEFAULT_SETTINGS: dict[str, str] = {
    "stt_engine": "whisper",
    "whisper_model": "large-v3-turbo",
    "language": "id",
    "mic_device_id": "",
    "auto_refine": "true",
    "prompt_style": "singkat",
    "hotkey": "ctrl+shift+space",
    "always_on_top": "false",
    "default_model": "",
    "use_vocab_hints": "true",
    "theme": "dark",
    "mascot_color": "#000000",
    "mascot_eye_style": "kapsul",
    "mascot_type": "api",
    "ui_style": "default",
    "dock_side": "right",
    "dock_y_percent": "50",
    "auto_startup": "false",
    "monitor_index": "0",
    "onboarding_completed": "false",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_db(db_path: Path | None = None) -> None:
    conn = get_connection(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS session_cache (
                session_id TEXT PRIMARY KEY,
                file_path TEXT NOT NULL,
                title TEXT DEFAULT '',
                last_synced_msg_id INTEGER DEFAULT -1,
                context_summary TEXT DEFAULT '',
                vocabulary_hints TEXT DEFAULT '',
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS prompt_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT DEFAULT '',
                model_id TEXT DEFAULT '',
                style TEXT DEFAULT 'teknis_detail',
                raw_transcript TEXT NOT NULL,
                refined_prompt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS ignored_sessions (
                session_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL
            );
            """
        )
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )
        conn.commit()
    finally:
        conn.close()


def add_ignored_session(session_id: str, db_path: Path | None = None) -> None:
    if not session_id:
        return
    conn = get_connection(db_path)
    try:
        conn.execute(
            "INSERT OR IGNORE INTO ignored_sessions (session_id, created_at) VALUES (?, ?)",
            (session_id, utc_now_iso()),
        )
        conn.commit()
    finally:
        conn.close()


def get_ignored_sessions(db_path: Path | None = None) -> set[str]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT session_id FROM ignored_sessions").fetchall()
        return {str(row["session_id"]) for row in rows}
    finally:
        conn.close()


def get_session_cache(session_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT * FROM session_cache WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def upsert_session_cache(
    session_id: str,
    file_path: str,
    title: str,
    last_synced_msg_id: int,
    context_summary: str,
    vocabulary_hints: str = "",
    db_path: Path | None = None,
) -> None:
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            INSERT INTO session_cache (
                session_id, file_path, title, last_synced_msg_id,
                context_summary, vocabulary_hints, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                file_path = excluded.file_path,
                title = excluded.title,
                last_synced_msg_id = excluded.last_synced_msg_id,
                context_summary = excluded.context_summary,
                vocabulary_hints = excluded.vocabulary_hints,
                updated_at = excluded.updated_at
            """,
            (
                session_id,
                file_path,
                title,
                last_synced_msg_id,
                context_summary,
                vocabulary_hints,
                utc_now_iso(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def add_prompt_history(
    session_id: str,
    model_id: str,
    style: str,
    raw_transcript: str,
    refined_prompt: str,
    db_path: Path | None = None,
) -> int:
    conn = get_connection(db_path)
    try:
        cursor = conn.execute(
            """
            INSERT INTO prompt_history (
                session_id, model_id, style, raw_transcript, refined_prompt, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, model_id, style, raw_transcript, refined_prompt, utc_now_iso()),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def list_prompt_history(limit: int = 30, db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM prompt_history ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def delete_prompt_history(history_id: int, db_path: Path | None = None) -> bool:
    conn = get_connection(db_path)
    try:
        cursor = conn.execute("DELETE FROM prompt_history WHERE id = ?", (history_id,))
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def get_all_settings(db_path: Path | None = None) -> dict[str, str]:
    conn = get_connection(db_path)
    try:
        rows = conn.execute("SELECT key, value FROM settings").fetchall()
        merged = dict(DEFAULT_SETTINGS)
        for row in rows:
            merged[str(row["key"])] = str(row["value"])
        return merged
    finally:
        conn.close()


def update_settings(updates: dict[str, str], db_path: Path | None = None) -> dict[str, str]:
    conn = get_connection(db_path)
    try:
        for key, value in updates.items():
            conn.execute(
                """
                INSERT INTO settings (key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, str(value)),
            )
        conn.commit()
    finally:
        conn.close()
    return get_all_settings(db_path)
