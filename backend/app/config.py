from __future__ import annotations

import os
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"


def get_antigravity_home() -> Path:
    override = os.environ.get("PIXA_AGY_HOME")
    if override:
        return Path(override)
    return Path.home() / ".gemini" / "antigravity-cli"


def get_brain_dir() -> Path:
    return get_antigravity_home() / "brain"


def get_data_dir() -> Path:
    override = os.environ.get("PIXA_DATA_DIR")
    if override:
        path = Path(override)
    else:
        path = Path.home() / ".pixa"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_db_path() -> Path:
    return get_data_dir() / "pixa.db"


def get_agy_executable() -> str:
    found = shutil.which("agy")
    if found:
        return found
    fallback = Path.home() / "AppData" / "Local" / "agy" / "bin" / "agy.exe"
    return str(fallback)


HOST = os.environ.get("PIXA_HOST", "127.0.0.1")
PORT = int(os.environ.get("PIXA_PORT", "18765"))
INTERNAL_TASK_MARKER = "[PIXA_INTERNAL_TASK]"
