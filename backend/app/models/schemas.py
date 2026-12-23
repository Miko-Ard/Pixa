from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


SyncStatusType = Literal["synced", "pending", "updating", "unsynced", "error"]
PromptStyleType = Literal["singkat", "teknis_detail", "bug_report"]


class ModelInfo(BaseModel):
    id: str
    name: str


class SessionInfo(BaseModel):
    id: str
    title: str
    file_path: str
    modified_at: str
    size: str = ""
    status: str = "idle"
    sync_status: SyncStatusType = "unsynced"
    last_synced_msg_id: int = -1
    new_msg_count: int = 0
    has_summary: bool = False


class MessageItem(BaseModel):
    step_index: int
    role: Literal["user", "assistant"]
    content: str
    created_at: str = ""


class SyncRequest(BaseModel):
    model_id: str = "gemini-4-hydrogen-low"
    force_full: bool = False


class ContextSnapshotResponse(BaseModel):
    session_id: str
    title: str = ""
    sync_status: SyncStatusType = "synced"
    last_synced_msg_id: int = -1
    new_msg_count: int = 0
    context_summary: str = ""
    vocabulary_hints: str = ""
    recent_messages: list[MessageItem] = Field(default_factory=list)
    updated_at: str = ""
    tokens_saved_by_cache: bool = False
    error: str | None = None


class TranscribeResponse(BaseModel):
    text: str
    language: str = ""
    duration_seconds: float = 0.0
    model: str = ""
    device: str = ""
    compute_type: str = ""
    processing_seconds: float = 0.0


class AudioLevelResponse(BaseModel):
    recording: bool
    duration_seconds: float
    levels: list[float]


class RefineRequest(BaseModel):
    model_id: str
    session_id: str = ""
    raw_transcript: str
    style: PromptStyleType = "teknis_detail"
    auto_sync: bool = True


class RefineResponse(BaseModel):
    refined_prompt: str
    context_used: bool
    tokens_saved_by_cache: bool
    style: PromptStyleType
    history_id: int
    recent_messages_count: int = 0
    session_id: str = ""


class HistoryItem(BaseModel):
    id: int
    session_id: str
    model_id: str
    style: str
    raw_transcript: str
    refined_prompt: str
    created_at: str


class SettingsModel(BaseModel):
    stt_engine: Literal["web_speech", "whisper"] = "whisper"
    whisper_model: Literal["small", "large-v3-turbo"] = "large-v3-turbo"
    language: Literal["id", "auto", "en"] = "id"
    mic_device_id: str = ""
    auto_refine: bool = True
    prompt_style: PromptStyleType = "singkat"
    hotkey: str = "ctrl+shift+space"
    always_on_top: bool = False
    default_model: str = ""
    use_vocab_hints: bool = True
    theme: Literal["light", "dark"] = "dark"
    mascot_color: str = "#000000"
    mascot_eye_style: Literal["kapsul", "bulat", "sipit"] = "kapsul"
    mascot_type: Literal["api", "kucing", "chibi"] = "api"
    ui_style: Literal["default", "liquid_glass"] = "default"
    dock_side: Literal["right", "left"] = "right"
    dock_y_percent: int = Field(default=50, ge=5, le=95)
    auto_startup: bool = False
    monitor_index: int = Field(default=0, ge=0)
    onboarding_completed: bool = False


class SettingsUpdateRequest(BaseModel):
    stt_engine: Literal["web_speech", "whisper"] | None = None
    whisper_model: Literal["small", "large-v3-turbo"] | None = None
    language: Literal["id", "auto", "en"] | None = None
    mic_device_id: str | None = None
    auto_refine: bool | None = None
    prompt_style: PromptStyleType | None = None
    hotkey: str | None = None
    always_on_top: bool | None = None
    default_model: str | None = None
    use_vocab_hints: bool | None = None
    theme: Literal["light", "dark"] | None = None
    mascot_color: str | None = None
    mascot_eye_style: Literal["kapsul", "bulat", "sipit"] | None = None
    mascot_type: Literal["api", "kucing", "chibi"] | None = None
    ui_style: Literal["default", "liquid_glass"] | None = None
    dock_side: Literal["right", "left"] | None = None
    dock_y_percent: int | None = None
    auto_startup: bool | None = None
    monitor_index: int | None = None
    onboarding_completed: bool | None = None


class STTDownloadRequest(BaseModel):
    model_name: Literal["small", "large-v3-turbo"] = "large-v3-turbo"
