export type SyncStatusType = "synced" | "pending" | "updating" | "unsynced" | "error";
export type PromptStyleType = "singkat" | "teknis_detail" | "bug_report";
export type ThemeMode = "light" | "dark";
export type MascotEyeStyle = "kapsul" | "bulat" | "sipit";
export type MascotType = "api" | "kucing" | "chibi";
export type MascotExpression = "kedip" | "sipit" | "melirik" | "dengar" | "tidur" | "kaget";
export type UIStyleMode = "default" | "liquid_glass";
export type DockSide = "right" | "left";

export interface ModelInfo {
  id: string;
  name: string;
}

export interface SessionInfo {
  id: string;
  title: string;
  file_path: string;
  modified_at: string;
  size: string;
  status: string;
  sync_status: SyncStatusType;
  last_synced_msg_id: number;
  new_msg_count: number;
  has_summary: boolean;
}

export interface MessageItem {
  step_index: number;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface ContextSnapshotResponse {
  session_id: string;
  title: string;
  sync_status: SyncStatusType;
  last_synced_msg_id: number;
  new_msg_count: number;
  context_summary: string;
  vocabulary_hints: string;
  recent_messages: MessageItem[];
  updated_at: string;
  tokens_saved_by_cache: boolean;
  error?: string | null;
}

export interface TranscribeResponse {
  text: string;
  language: string;
  duration_seconds: number;
  model: string;
  device: string;
  compute_type: string;
  processing_seconds: number;
}

export interface AudioLevelResponse {
  recording: boolean;
  duration_seconds: number;
  levels: number[];
}

export interface RefineResponse {
  refined_prompt: string;
  context_used: boolean;
  tokens_saved_by_cache: boolean;
  style: PromptStyleType;
  history_id: number;
  recent_messages_count: number;
  session_id: string;
}

export interface HistoryItem {
  id: number;
  session_id: string;
  model_id: string;
  style: string;
  raw_transcript: string;
  refined_prompt: string;
  created_at: string;
}

export interface SettingsModel {
  stt_engine: "web_speech" | "whisper";
  whisper_model: "small" | "large-v3-turbo";
  language: "id" | "auto" | "en";
  mic_device_id: string;
  auto_refine: boolean;
  prompt_style: PromptStyleType;
  hotkey: string;
  always_on_top: boolean;
  default_model: string;
  use_vocab_hints: boolean;
  theme: ThemeMode;
  mascot_color: string;
  mascot_eye_style: MascotEyeStyle;
  mascot_type: MascotType;
  ui_style: UIStyleMode;
  dock_side: DockSide;
  dock_y_percent: number;
  auto_startup: boolean;
  monitor_index: number;
  onboarding_completed: boolean;
}

export interface AudioDevice {
  id: string;
  name: string;
  is_default: boolean;
}

export interface MonitorInfo {
  index: number;
  name: string;
  label: string;
  width: number;
  height: number;
  dpi: number;
  scale: number;
  is_primary: boolean;
}

export type STTDownloadStage = "idle" | "downloading" | "loading" | "ready" | "error";

export interface STTStatusResponse {
  model: string;
  device: string;
  compute_type: string;
  loaded: boolean;
  loading: boolean;
  error?: string | null;
  downloaded_models: Record<string, boolean>;
  active_model_downloaded: boolean;
  downloading: boolean;
  download_model: string;
  download_stage: STTDownloadStage;
  download_progress: number;
  downloaded_bytes: number;
  total_bytes: number;
  download_error?: string | null;
}

export interface HealthResponse {
  status: string;
  agy_executable: string;
  brain_dir: string;
  stt: STTStatusResponse;
}
