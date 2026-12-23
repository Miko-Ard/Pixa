from __future__ import annotations

import logging
import re
import sys

from fastapi import APIRouter

from app.config import PROJECT_ROOT
from app.database import get_all_settings, update_settings
from app.models.schemas import SettingsModel, SettingsUpdateRequest
from app.services.stt_service import stt_service

logger = logging.getLogger(__name__)

_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _sanitize_hex_color(value: str | None, fallback: str = "#000000") -> str:
    raw = (value or "").strip()
    if not _HEX_COLOR_RE.match(raw):
        return fallback
    if len(raw) == 4:
        r, g, b = raw[1], raw[2], raw[3]
        return f"#{r}{r}{g}{g}{b}{b}".upper()
    return raw.upper()


def _safe_int(value: str | None, fallback: int) -> int:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return fallback

router = APIRouter(prefix="/settings", tags=["settings"])

_RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE_NAME = "Pixa"


def _apply_windows_startup(enabled: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}"'
                else:
                    script_path = PROJECT_ROOT / "scripts" / "start_pixa.ps1"
                    cmd = (
                        'powershell.exe -WindowStyle Hidden -ExecutionPolicy Bypass '
                        f'-File "{script_path}"'
                    )
                winreg.SetValueEx(key, _RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, _RUN_VALUE_NAME)
                except FileNotFoundError:
                    pass
    except Exception as exc:
        logger.warning("Failed to update Windows startup registry: %s", exc)


def _to_model(raw: dict[str, str]) -> SettingsModel:
    return SettingsModel(
        stt_engine=raw.get("stt_engine", "whisper"),  # type: ignore[arg-type]
        whisper_model=raw.get("whisper_model", "large-v3-turbo"),  # type: ignore[arg-type]
        language=raw.get("language", "id"),  # type: ignore[arg-type]
        mic_device_id=raw.get("mic_device_id", ""),
        auto_refine=raw.get("auto_refine", "true").lower() == "true",
        prompt_style=raw.get("prompt_style", "singkat"),  # type: ignore[arg-type]
        hotkey=raw.get("hotkey", "ctrl+shift+space"),
        always_on_top=raw.get("always_on_top", "false").lower() == "true",
        default_model=raw.get("default_model", ""),
        use_vocab_hints=raw.get("use_vocab_hints", "true").lower() == "true",
        theme=raw.get("theme", "dark"),  # type: ignore[arg-type]
        mascot_color=_sanitize_hex_color(raw.get("mascot_color"), "#000000"),
        mascot_eye_style=raw.get("mascot_eye_style", "kapsul"),  # type: ignore[arg-type]
        mascot_type=raw.get("mascot_type", "api"),  # type: ignore[arg-type]
        ui_style=raw.get("ui_style", "default"),  # type: ignore[arg-type]
        dock_side=raw.get("dock_side", "right"),  # type: ignore[arg-type]
        dock_y_percent=max(5, min(95, _safe_int(raw.get("dock_y_percent"), 50))),
        auto_startup=raw.get("auto_startup", "false").lower() == "true",
        monitor_index=max(0, _safe_int(raw.get("monitor_index"), 0)),
        onboarding_completed=raw.get("onboarding_completed", "false").lower() == "true",
    )


@router.get("", response_model=SettingsModel)
async def read_settings() -> SettingsModel:
    return _to_model(get_all_settings())


@router.put("", response_model=SettingsModel)
async def write_settings(body: SettingsUpdateRequest) -> SettingsModel:
    updates: dict[str, str] = {}
    if body.stt_engine is not None:
        updates["stt_engine"] = body.stt_engine
    if body.whisper_model is not None:
        updates["whisper_model"] = body.whisper_model
        current = stt_service.get_status()
        if current["loaded"] and current["model"] != body.whisper_model:
            stt_service.unload()
    if body.language is not None:
        updates["language"] = body.language
    if body.mic_device_id is not None:
        updates["mic_device_id"] = body.mic_device_id
    if body.auto_refine is not None:
        updates["auto_refine"] = "true" if body.auto_refine else "false"
    if body.prompt_style is not None:
        updates["prompt_style"] = body.prompt_style
    if body.hotkey is not None:
        updates["hotkey"] = body.hotkey
    if body.always_on_top is not None:
        updates["always_on_top"] = "true" if body.always_on_top else "false"
    if body.default_model is not None:
        updates["default_model"] = body.default_model
    if body.use_vocab_hints is not None:
        updates["use_vocab_hints"] = "true" if body.use_vocab_hints else "false"
    if body.theme is not None:
        updates["theme"] = body.theme
    if body.mascot_color is not None:
        updates["mascot_color"] = _sanitize_hex_color(body.mascot_color, "#000000")
    if body.mascot_eye_style is not None:
        updates["mascot_eye_style"] = body.mascot_eye_style
    if body.mascot_type is not None:
        updates["mascot_type"] = body.mascot_type
    if body.ui_style is not None:
        updates["ui_style"] = body.ui_style
    if body.dock_side is not None:
        updates["dock_side"] = body.dock_side
    if body.dock_y_percent is not None:
        updates["dock_y_percent"] = str(max(5, min(95, int(body.dock_y_percent))))
    if body.auto_startup is not None:
        updates["auto_startup"] = "true" if body.auto_startup else "false"
        _apply_windows_startup(body.auto_startup)
    if body.monitor_index is not None:
        updates["monitor_index"] = str(max(0, int(body.monitor_index)))
    if body.onboarding_completed is not None:
        updates["onboarding_completed"] = "true" if body.onboarding_completed else "false"

    raw = update_settings(updates) if updates else get_all_settings()
    return _to_model(raw)
