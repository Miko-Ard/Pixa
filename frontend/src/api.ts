import type {
  AudioDevice,
  AudioLevelResponse,
  ContextSnapshotResponse,
  HealthResponse,
  HistoryItem,
  ModelInfo,
  MonitorInfo,
  PromptStyleType,
  RefineResponse,
  SessionInfo,
  SettingsModel,
  STTStatusResponse,
  TranscribeResponse,
} from "./types";

const DEFAULT_BASE =
  typeof window !== "undefined" && window.location.port === "18765"
    ? ""
    : "http://127.0.0.1:18765";

export const API_BASE = DEFAULT_BASE;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      if (data && typeof data.detail === "string") {
        message = data.detail;
      }
    } catch {
      // keep fallback message
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),

  listModels: (refresh = false) =>
    request<ModelInfo[]>(`/models${refresh ? "?refresh=true" : ""}`),

  listSessions: (limit = 50) =>
    request<SessionInfo[]>(`/sessions?limit=${limit}`),

  setActiveSession: (sessionId: string) =>
    request<{ active_session_id: string | null }>("/watcher/active-session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId }),
    }),

  getSessionContext: (sessionId: string) =>
    request<ContextSnapshotResponse>(`/sessions/${encodeURIComponent(sessionId)}/context`),

  syncSession: (sessionId: string, modelId: string, forceFull = false) =>
    request<ContextSnapshotResponse>(`/sessions/${encodeURIComponent(sessionId)}/sync`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model_id: modelId, force_full: forceFull }),
    }),

  audioStart: () =>
    request<{ recording: boolean }>("/audio/start", { method: "POST" }),

  audioDevices: () => request<AudioDevice[]>("/audio/devices"),

  listMonitors: () => request<MonitorInfo[]>("/display/monitors"),

  audioPartial: (sessionId: string) =>
    request<{ text: string; recording: boolean }>(
      `/audio/partial?session_id=${encodeURIComponent(sessionId)}`
    ),

  audioLevel: () => request<AudioLevelResponse>("/audio/level"),

  audioStop: (sessionId: string, modelName?: string) => {
    const form = new FormData();
    form.append("session_id", sessionId);
    if (modelName) form.append("model_name", modelName);
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 90000);
    return request<TranscribeResponse>("/audio/stop", {
      method: "POST",
      body: form,
      signal: controller.signal,
    }).finally(() => window.clearTimeout(timer));
  },

  refinePrompt: (payload: {
    model_id: string;
    session_id: string;
    raw_transcript: string;
    style: PromptStyleType;
    auto_sync?: boolean;
  }) =>
    request<RefineResponse>("/refine", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  listHistory: (limit = 30) => request<HistoryItem[]>(`/history?limit=${limit}`),

  deleteHistory: (id: number) =>
    request<{ deleted: boolean }>(`/history/${id}`, { method: "DELETE" }),

  getSettings: () => request<SettingsModel>("/settings"),

  updateSettings: (updates: Partial<SettingsModel>) =>
    request<SettingsModel>("/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(updates),
    }),

  sttStatus: () => request<STTStatusResponse>("/stt/status"),

  downloadSttModel: (modelName: "small" | "large-v3-turbo") =>
    request<STTStatusResponse>("/stt/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ model_name: modelName }),
    }),

  dismissSttDownload: () =>
    request<STTStatusResponse>("/stt/download/dismiss", {
      method: "POST",
    }),
};
