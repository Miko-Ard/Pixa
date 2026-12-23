from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
import threading
import time
from typing import Any

from app.config import INTERNAL_TASK_MARKER, get_agy_executable
from app.database import add_ignored_session
from app.models.schemas import ModelInfo

logger = logging.getLogger(__name__)

_MODELS_CACHE: list[ModelInfo] = []
_MODELS_CACHE_TS: float = 0.0
_MODELS_TTL_SECONDS = 300.0
_MODELS_LOCK = threading.Lock()

FALLBACK_MODELS = [
    ModelInfo(id="gemini-4-hydrogen-low", name="Gemini Hydrogen (Low)"),
    ModelInfo(id="gemini-4-hydrogen-medium", name="Gemini Hydrogen (Medium)"),
    ModelInfo(id="gemini-4-neon-medium", name="Gemini Neon (Medium)"),
    ModelInfo(id="gemini-4-neon-high", name="Gemini Neon (High)"),
]


def _win_creation_flags() -> int:
    if sys.platform == "win32":
        return getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return 0


def list_models(force_refresh: bool = False) -> list[ModelInfo]:
    global _MODELS_CACHE, _MODELS_CACHE_TS
    now = time.monotonic()
    with _MODELS_LOCK:
        if not force_refresh and _MODELS_CACHE and (now - _MODELS_CACHE_TS) < _MODELS_TTL_SECONDS:
            return list(_MODELS_CACHE)

    agy_exe = get_agy_executable()
    try:
        proc = subprocess.run(
            [agy_exe, "models"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=25,
            creationflags=_win_creation_flags(),
            shell=False,
        )
        if proc.returncode != 0:
            logger.warning("agy models returned %s: %s", proc.returncode, proc.stderr.strip())
            return list(_MODELS_CACHE or FALLBACK_MODELS)

        parsed: list[ModelInfo] = []
        for raw_line in proc.stdout.splitlines():
            line = raw_line.strip()
            if not line or line.lower().startswith("fetching available"):
                continue
            if "\t" in line:
                model_id, display_name = line.split("\t", 1)
                model_id = model_id.strip()
                display_name = display_name.strip() or model_id
                if model_id:
                    parsed.append(ModelInfo(id=model_id, name=display_name))
            else:
                parts = re.split(r"\s{2,}", line, maxsplit=1)
                if parts and parts[0]:
                    parsed.append(
                        ModelInfo(id=parts[0].strip(), name=(parts[1] if len(parts) > 1 else parts[0]).strip())
                    )

        if parsed:
            with _MODELS_LOCK:
                _MODELS_CACHE = parsed
                _MODELS_CACHE_TS = time.monotonic()
            return list(parsed)
    except Exception as exc:
        logger.warning("Failed to list Antigravity models: %s", exc)

    return list(_MODELS_CACHE or FALLBACK_MODELS)


_CONV_LINE_RE = re.compile(
    r"^([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\s+"
    r"(\S+(?:\s+[KMGT]?B)?)\s+"
    r"(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})\s+"
    r"(\S+)\s+"
    r"(.*)$"
)


def list_conversations_cli(timeout: int = 20) -> dict[str, dict[str, Any]]:
    agy_exe = get_agy_executable()
    try:
        proc = subprocess.run(
            [agy_exe, "conversations", "list", "--limit", "0"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_win_creation_flags(),
            shell=False,
        )
        if proc.returncode != 0:
            logger.warning("agy conversations list returned %s: %s", proc.returncode, proc.stderr.strip())
            return {}

        result: dict[str, dict[str, Any]] = {}
        for raw_line in proc.stdout.splitlines():
            line = raw_line.strip()
            match = _CONV_LINE_RE.match(line)
            if not match:
                continue
            conv_id, size_str, modified_str, status_str, title = match.groups()
            title = title.strip()
            if title == "(untitled)":
                title = ""
            result[conv_id] = {
                "size": size_str.strip(),
                "modified": modified_str.strip(),
                "status": status_str.strip(),
                "title": title,
            }
        return result
    except Exception as exc:
        logger.warning("Failed to run agy conversations list: %s", exc)
        return {}


def _cleanup_ephemeral_conversation(conversation_id: str) -> None:
    if not conversation_id:
        return
    agy_exe = get_agy_executable()
    try:
        subprocess.run(
            [agy_exe, "conversations", "clean", "--yes", conversation_id],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            creationflags=_win_creation_flags(),
            shell=False,
        )
    except Exception as exc:
        logger.debug("Background cleanup failed for %s: %s", conversation_id, exc)


def _extract_json_payload(stdout: str) -> dict[str, Any]:
    text = stdout.strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        for line in reversed(text.splitlines()):
            line = line.strip()
            if line.startswith("{") and line.endswith("}"):
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
    return {"response": text}


def invoke_prompt(model_id: str, prompt: str, timeout: int = 90) -> str:
    """Invoke Antigravity CLI non-interactively with strict anti-loop guards."""
    agy_exe = get_agy_executable()
    bounded_prompt = prompt
    if len(bounded_prompt) > 15500:
        bounded_prompt = bounded_prompt[:15500]

    full_prompt = (
        f"{INTERNAL_TASK_MARKER}\n"
        "(Ignore the marker above; it prevents internal tool loops. "
        "Output ONLY the requested result with no preamble or commentary.)\n\n"
        f"{bounded_prompt}"
    )

    cmd = [
        agy_exe,
        "--model",
        model_id or "gemini-4-hydrogen-low",
        "--disable-slash-commands",
        "--output-format",
        "json",
        "-p",
        full_prompt,
    ]

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=_win_creation_flags(),
        shell=False,
    )

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"Antigravity CLI error ({proc.returncode}): {err[:400]}")

    payload = _extract_json_payload(proc.stdout)
    conv_id = str(payload.get("conversation_id") or "").strip()
    if conv_id:
        add_ignored_session(conv_id)
        threading.Thread(
            target=_cleanup_ephemeral_conversation,
            args=(conv_id,),
            daemon=True,
        ).start()

    status = str(payload.get("status") or "").upper()
    if status and status != "SUCCESS":
        raise RuntimeError(f"Antigravity CLI returned status {status}: {payload.get('error', '')}")

    response = str(payload.get("response") or "").strip()
    return response
