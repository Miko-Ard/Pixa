from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import FRONTEND_DIST_DIR, get_agy_executable, get_brain_dir
from app.database import init_db
from app.routers import models, refine, sessions, settings, transcribe
from app.services.audio_service import recorder
from app.services.display_service import list_monitors
from app.services.stt_service import stt_service
from app.services.watcher_service import TranscriptWatcher

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

watcher = TranscriptWatcher()


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN201
    init_db()
    if os.environ.get("PIXA_DISABLE_WATCHER", "0") != "1":
        watcher.start()
    yield
    watcher.stop()
    recorder.abort()


app = FastAPI(
    title="Pixa Voice-to-Prompt API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$|^tauri://localhost$|^https?://tauri\.localhost$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(models.router)
app.include_router(sessions.router)
app.include_router(transcribe.router)
app.include_router(refine.router)
app.include_router(settings.router)


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "agy_executable": get_agy_executable(),
        "brain_dir": str(get_brain_dir()),
        "stt": stt_service.get_status(),
    }


@app.get("/display/monitors")
async def get_monitors() -> list[dict]:
    return list_monitors()


@app.post("/watcher/active-session")
async def set_active_session(payload: dict) -> dict[str, str | None]:
    sid = str(payload.get("session_id") or "").strip() or None
    watcher.set_active_session(sid)
    return {"active_session_id": sid}


# Serve built React frontend on the same local origin when available
if FRONTEND_DIST_DIR.is_dir():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/")
    async def serve_index() -> FileResponse:
        return FileResponse(str(FRONTEND_DIST_DIR / "index.html"))
