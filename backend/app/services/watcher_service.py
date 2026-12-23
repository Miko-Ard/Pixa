from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Callable

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from app.config import get_brain_dir
from app.database import get_ignored_sessions
from app.services.session_service import set_live_sync_status
from app.services.transcript_parser import is_internal_pixa_transcript

logger = logging.getLogger(__name__)


def _extract_session_id(path_str: str) -> str | None:
    path = Path(path_str)
    if path.name != "transcript.jsonl":
        return None
    # Expected: .../brain/<session_id>/.system_generated/logs/transcript.jsonl
    parts = path.parts
    if len(parts) >= 4 and parts[-2] == "logs" and parts[-3] == ".system_generated":
        return parts[-4]
    return None


class _TranscriptHandler(FileSystemEventHandler):
    def __init__(
        self,
        on_change: Callable[[str], None] | None = None,
        debounce_seconds: float = 1.5,
    ) -> None:
        super().__init__()
        self._on_change = on_change
        self._debounce_seconds = debounce_seconds
        self._timers: dict[str, threading.Timer] = {}
        self._lock = threading.Lock()

    def _schedule(self, session_id: str, path_str: str) -> None:
        if session_id in get_ignored_sessions():
            return
        if is_internal_pixa_transcript(Path(path_str)):
            return

        with self._lock:
            existing = self._timers.get(session_id)
            if existing is not None:
                existing.cancel()
            timer = threading.Timer(self._debounce_seconds, self._fire, args=(session_id,))
            timer.daemon = True
            self._timers[session_id] = timer
            timer.start()

    def _fire(self, session_id: str) -> None:
        with self._lock:
            self._timers.pop(session_id, None)
        set_live_sync_status(session_id, "pending")
        if self._on_change:
            try:
                self._on_change(session_id)
            except Exception as exc:
                logger.debug("Watcher callback failed for %s: %s", session_id, exc)

    def cancel_all(self) -> None:
        with self._lock:
            for timer in self._timers.values():
                timer.cancel()
            self._timers.clear()

    def on_modified(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        sid = _extract_session_id(str(event.src_path))
        if sid:
            self._schedule(sid, str(event.src_path))

    def on_created(self, event: FileSystemEvent) -> None:
        if event.is_directory:
            return
        sid = _extract_session_id(str(event.src_path))
        if sid:
            self._schedule(sid, str(event.src_path))


class TranscriptWatcher:
    def __init__(self, on_change: Callable[[str], None] | None = None) -> None:
        self._observer: Observer | None = None
        self._handler: _TranscriptHandler | None = None
        self._on_change = on_change
        self._active_session_id: str | None = None

    def set_active_session(self, session_id: str | None) -> None:
        self._active_session_id = session_id

    @property
    def active_session_id(self) -> str | None:
        return self._active_session_id

    def start(self) -> None:
        brain_dir = get_brain_dir()
        if not brain_dir.is_dir():
            logger.info("Brain directory not found for watcher: %s", brain_dir)
            return
        if self._observer is not None:
            return
        handler = _TranscriptHandler(on_change=self._on_change)
        observer = Observer()
        observer.schedule(handler, str(brain_dir), recursive=True)
        observer.daemon = True
        observer.start()
        self._handler = handler
        self._observer = observer
        logger.info("Started transcript watcher on %s", brain_dir)

    def stop(self) -> None:
        if self._handler is not None:
            self._handler.cancel_all()
            self._handler = None
        if self._observer is not None:
            self._observer.stop()
            self._observer.join(timeout=3)
            self._observer = None
            logger.info("Stopped transcript watcher")
