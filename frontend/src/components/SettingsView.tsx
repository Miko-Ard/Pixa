import { useEffect, useState } from "react";
import { ArrowLeft, Check, Copy, Download, Loader2, RefreshCw, RotateCcw, Trash2 } from "lucide-react";
import { api } from "../api";
import { CustomSelect } from "./CustomSelect";
import { PixaMascot } from "./PixaMascot";
import { MASCOT_PRESETS, deriveMascotPalette } from "../utils/colorTheme";
import { desktopBridge } from "../utils/desktopBridge";
import type {
  AudioDevice,
  ContextSnapshotResponse,
  HistoryItem,
  MascotExpression,
  MascotEyeStyle,
  MascotType,
  ModelInfo,
  MonitorInfo,
  SessionInfo,
  SettingsModel,
  STTStatusResponse,
} from "../types";

interface SettingsViewProps {
  settings: SettingsModel;
  initialTab?: SettingsTab;
  sttStatus: STTStatusResponse | null;
  onDownloadModel: (modelName: "small" | "large-v3-turbo") => void;
  onReplayOnboarding: () => void;
  sessions: SessionInfo[];
  selectedSessionId: string;
  onSelectSession: (id: string) => void;
  onRefreshSessions: () => void;
  loadingSessions: boolean;
  models: ModelInfo[];
  selectedModelId: string;
  onSelectModel: (id: string) => void;
  snapshot: ContextSnapshotResponse | null;
  syncing: boolean;
  onSyncContext: (forceFull: boolean) => void;
  history: HistoryItem[];
  onLoadHistoryItem: (item: HistoryItem) => void;
  onDeleteHistoryItem: (id: number) => void;
  onUpdateSettings: (updates: Partial<SettingsModel>) => void;
  onBack: () => void;
}

type SettingsTab = "maskot" | "tampilan" | "ai";

const MASCOT_OPTIONS: { value: MascotType; label: string }[] = [
  { value: "api", label: "Api" },
  { value: "kucing", label: "Kucing" },
  { value: "chibi", label: "Chibi" },
];

const EYE_OPTIONS: { value: MascotEyeStyle; label: string }[] = [
  { value: "kapsul", label: "Kapsul" },
  { value: "bulat", label: "Bulat" },
  { value: "sipit", label: "Sipit" },
];

const EXPRESSION_TESTS: { value: MascotExpression; label: string }[] = [
  { value: "kedip", label: "Kedip" },
  { value: "sipit", label: "Sipit" },
  { value: "melirik", label: "Melirik" },
  { value: "dengar", label: "Dengar" },
  { value: "tidur", label: "Tidur" },
  { value: "kaget", label: "Kaget" },
];

export function SettingsView({
  settings,
  initialTab = "maskot",
  sttStatus,
  onDownloadModel,
  onReplayOnboarding,
  sessions,
  selectedSessionId,
  onSelectSession,
  onRefreshSessions,
  loadingSessions,
  models,
  selectedModelId,
  onSelectModel,
  snapshot,
  syncing,
  onSyncContext,
  history,
  onLoadHistoryItem,
  onDeleteHistoryItem,
  onUpdateSettings,
  onBack,
}: SettingsViewProps) {
  const [tab, setTab] = useState<SettingsTab>(initialTab);
  const [devices, setDevices] = useState<AudioDevice[]>([]);
  const [monitors, setMonitors] = useState<MonitorInfo[]>([]);
  const [forcedExpr, setForcedExpr] = useState<MascotExpression | null>(null);
  const [copiedId, setCopiedId] = useState<number | null>(null);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  const palette = deriveMascotPalette(settings.mascot_color, settings.theme);
  const isSelectedModelDownloaded = Boolean(
    sttStatus?.downloaded_models?.[settings.whisper_model]
  );
  const isSelectedModelLoaded = Boolean(
    sttStatus?.loaded && sttStatus.model === settings.whisper_model
  );
  const modelSizeHint = settings.whisper_model === "small" ? "~484 MB" : "~1.6 GB";

  useEffect(() => {
    api
      .audioDevices()
      .then((list) => setDevices(list))
      .catch(() => setDevices([]));
    api
      .listMonitors()
      .then((list) => setMonitors(list))
      .catch(() => setMonitors([]));
  }, []);

  const triggerExpression = (expr: MascotExpression) => {
    setForcedExpr(expr);
    window.setTimeout(() => {
      setForcedExpr((prev) => (prev === expr ? null : prev));
    }, 1500);
  };

  const copyHistoryText = async (item: HistoryItem) => {
    try {
      await navigator.clipboard.writeText(item.refined_prompt);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = item.refined_prompt;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    setCopiedId(item.id);
    window.setTimeout(() => setCopiedId((prev) => (prev === item.id ? null : prev)), 1400);
  };

  const sessionOptions = [
    { value: "", label: "Tanpa konteks sesi" },
    ...sessions.map((s) => ({ value: s.id, label: s.title })),
  ];

  const modelOptions = models.map((m) => ({ value: m.id, label: m.name }));

  const monitorOptions = monitors.map((m) => ({
    value: String(m.index),
    label: m.label,
  }));

  const micOptions = [
    { value: "", label: "Default Mic" },
    ...devices.map((d) => ({ value: d.id, label: d.name })),
  ];

  const yPercent = settings.dock_y_percent ?? 50;
  const yLabel = yPercent < 32 ? "Atas" : yPercent > 68 ? "Bawah" : "Tengah";

  return (
    <div className="settings-view">
      {/* Sticky Header */}
      <header className="settings-header">
        <button type="button" className="back-pill" onClick={onBack}>
          <ArrowLeft size={14} />
          Kembali
        </button>
        <h2 className="settings-title">Pengaturan</h2>
      </header>

      {/* Clean 3-tab switcher */}
      <nav className="settings-tabs" role="tablist" aria-label="Kategori pengaturan">
        <button
          type="button"
          role="tab"
          aria-selected={tab === "maskot"}
          className={`stab-btn ${tab === "maskot" ? "active" : ""}`}
          onClick={() => setTab("maskot")}
        >
          Maskot
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "tampilan"}
          className={`stab-btn ${tab === "tampilan" ? "active" : ""}`}
          onClick={() => setTab("tampilan")}
        >
          Tampilan
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === "ai"}
          className={`stab-btn ${tab === "ai" ? "active" : ""}`}
          onClick={() => setTab("ai")}
        >
          AI &amp; Suara
        </button>
      </nav>

      <div className="settings-scroll">
        {/* === TAB 1: MASKOT === */}
        {tab === "maskot" && (
          <>
            <section
              className="expr-preview-card"
              style={
                {
                  "--preview-1": palette.mesh1,
                  "--preview-2": palette.mesh2,
                  "--preview-3": palette.mesh3,
                  "--preview-base": palette.surfaceBase,
                } as React.CSSProperties
              }
            >
              <PixaMascot
                mascotType={settings.mascot_type}
                color={settings.mascot_color}
                eyeStyle={settings.mascot_eye_style}
                theme={settings.theme}
                size={74}
                forcedExpression={forcedExpr}
                state={
                  forcedExpr === "dengar"
                    ? "listening"
                    : forcedExpr === "tidur"
                      ? "sleeping"
                      : "idle"
                }
              />
              <div className="expr-preview-right">
                <span className="expr-preview-title">Ekspresi</span>
                <div className="expr-pills">
                  {EXPRESSION_TESTS.map((btn) => (
                    <button
                      key={btn.value}
                      type="button"
                      className={`expr-btn ${forcedExpr === btn.value ? "active" : ""}`}
                      onClick={() => triggerExpression(btn.value)}
                    >
                      {btn.label}
                    </button>
                  ))}
                </div>
              </div>
            </section>

            <section className="settings-group">
              <span className="settings-field-label">Karakter maskot</span>
              <div className="mascot-picker-grid">
                {MASCOT_OPTIONS.map((opt) => {
                  const selected = settings.mascot_type === opt.value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      className={`mascot-pick-card ${selected ? "active" : ""}`}
                      onClick={() => onUpdateSettings({ mascot_type: opt.value })}
                    >
                      <PixaMascot
                        mascotType={opt.value}
                        color={settings.mascot_color}
                        eyeStyle={settings.mascot_eye_style}
                        theme={settings.theme}
                        size={44}
                        interactive={false}
                      />
                      <span>{opt.label}</span>
                    </button>
                  );
                })}
              </div>
            </section>

            <section className="settings-group">
              <div className="settings-group-head">
                <span className="settings-field-label">Warna</span>
                <label className="custom-color-wrap">
                  <span>Custom</span>
                  <input
                    type="color"
                    className="custom-color-input"
                    value={settings.mascot_color}
                    onChange={(e) => onUpdateSettings({ mascot_color: e.target.value })}
                    aria-label="Pilih warna maskot kustom"
                  />
                </label>
              </div>
              <div className="color-swatches">
                {MASCOT_PRESETS.map((preset) => {
                  const selected =
                    settings.mascot_color.toLowerCase() === preset.color.toLowerCase();
                  return (
                    <button
                      key={preset.id}
                      type="button"
                      className={`color-swatch ${selected ? "selected" : ""}`}
                      style={{ background: preset.gradient }}
                      title={preset.label}
                      aria-label={preset.label}
                      onClick={() => onUpdateSettings({ mascot_color: preset.color })}
                    />
                  );
                })}
              </div>
            </section>

            <section className="settings-group">
              <span className="settings-field-label">Bentuk mata</span>
              <div className="seg-grid-3">
                {EYE_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    className={`seg-btn ${settings.mascot_eye_style === opt.value ? "active" : ""}`}
                    onClick={() => onUpdateSettings({ mascot_eye_style: opt.value })}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </section>
          </>
        )}

        {/* === TAB 2: TAMPILAN === */}
        {tab === "tampilan" && (
          <>
            <section className="settings-group">
              <span className="settings-field-label">Tema</span>
              <div className="seg-grid-2">
                <button
                  type="button"
                  className={`seg-btn ${settings.theme === "light" ? "active" : ""}`}
                  onClick={() => onUpdateSettings({ theme: "light" })}
                >
                  Terang
                </button>
                <button
                  type="button"
                  className={`seg-btn ${settings.theme === "dark" ? "active" : ""}`}
                  onClick={() => onUpdateSettings({ theme: "dark" })}
                >
                  Gelap
                </button>
              </div>
            </section>

            <section className="settings-group">
              <span className="settings-field-label">Gaya permukaan</span>
              <div className="seg-grid-2">
                <button
                  type="button"
                  className={`seg-btn ${settings.ui_style === "default" ? "active" : ""}`}
                  onClick={() => onUpdateSettings({ ui_style: "default" })}
                >
                  Default
                </button>
                <button
                  type="button"
                  className={`seg-btn ${settings.ui_style === "liquid_glass" ? "active" : ""}`}
                  onClick={() => onUpdateSettings({ ui_style: "liquid_glass" })}
                >
                  Liquid Glass
                </button>
              </div>
            </section>

            <div className="settings-divider" />

            <section className="settings-group">
              <span className="settings-field-label">Sisi layar</span>
              <div className="seg-grid-2">
                <button
                  type="button"
                  className={`seg-btn ${settings.dock_side === "left" ? "active" : ""}`}
                  onClick={() => {
                    onUpdateSettings({ dock_side: "left" });
                    desktopBridge.setDockPosition("left", yPercent);
                  }}
                >
                  Kiri
                </button>
                <button
                  type="button"
                  className={`seg-btn ${settings.dock_side === "right" ? "active" : ""}`}
                  onClick={() => {
                    onUpdateSettings({ dock_side: "right" });
                    desktopBridge.setDockPosition("right", yPercent);
                  }}
                >
                  Kanan
                </button>
              </div>
            </section>

            <section className="settings-group">
              <div className="settings-group-head">
                <span className="settings-field-label">Posisi vertikal</span>
                <span className="settings-value-pill">
                  {yLabel} · {yPercent}%
                </span>
              </div>
              <input
                type="range"
                min={5}
                max={95}
                step={1}
                value={yPercent}
                className="pos-slider"
                aria-label="Posisi vertikal Pixa"
                onChange={(e) => {
                  const nextY = parseInt(e.target.value, 10) || 50;
                  onUpdateSettings({ dock_y_percent: nextY });
                  desktopBridge.setDockPosition(settings.dock_side, nextY);
                }}
              />
              <div className="slider-labels">
                <span>Atas</span>
                <span>Tengah</span>
                <span>Bawah</span>
              </div>
            </section>

            {monitorOptions.length > 0 && (
              <section className="settings-group">
                <span className="settings-field-label">Monitor</span>
                <CustomSelect
                  value={String(settings.monitor_index ?? 0)}
                  options={monitorOptions}
                  ariaLabel="Pilih Monitor"
                  onChange={(val) => {
                    const idx = parseInt(val, 10) || 0;
                    onUpdateSettings({ monitor_index: idx });
                    desktopBridge.setMonitor(idx);
                  }}
                />
              </section>
            )}

            <div className="settings-divider" />

            <section className="settings-toggles">
              <button
                type="button"
                role="switch"
                aria-checked={settings.always_on_top}
                className="ios-toggle-row"
                onClick={() => onUpdateSettings({ always_on_top: !settings.always_on_top })}
              >
                <span>Pin (Tetap Terbuka)</span>
                <span className={`ios-switch ${settings.always_on_top ? "checked" : ""}`} />
              </button>

              <button
                type="button"
                role="switch"
                aria-checked={settings.auto_startup}
                className="ios-toggle-row"
                onClick={() => onUpdateSettings({ auto_startup: !settings.auto_startup })}
              >
                <span>Auto-startup Windows</span>
                <span className={`ios-switch ${settings.auto_startup ? "checked" : ""}`} />
              </button>
            </section>

            <div className="settings-divider" />

            <button
              type="button"
              className="replay-onboarding-btn"
              onClick={onReplayOnboarding}
            >
              <RotateCcw size={13} />
              Lihat Tutorial Awal
            </button>
          </>
        )}

        {/* === TAB 3: AI & SUARA === */}
        {tab === "ai" && (
          <>
            <section className="settings-group">
              <div className="settings-group-head">
                <span className="settings-field-label">Konteks sesi</span>
                <div className="inline-actions">
                  <button
                    type="button"
                    className="mini-chip-btn"
                    onClick={onRefreshSessions}
                    title="Muat ulang daftar sesi"
                  >
                    <RefreshCw size={11} className={loadingSessions ? "spin" : ""} />
                    Refresh
                  </button>
                  {selectedSessionId && (
                    <button
                      type="button"
                      className="mini-chip-btn"
                      disabled={syncing}
                      onClick={() => onSyncContext(false)}
                    >
                      {syncing ? <Loader2 size={11} className="spin" /> : "Sync"}
                    </button>
                  )}
                </div>
              </div>

              <CustomSelect
                value={selectedSessionId}
                options={sessionOptions}
                ariaLabel="Konteks sesi"
                onChange={onSelectSession}
              />

              {selectedSessionId && snapshot && (
                <span className="settings-hint">
                  {snapshot.sync_status === "synced" ? "Synced" : snapshot.sync_status} · Step{" "}
                  {snapshot.last_synced_msg_id}
                  {snapshot.new_msg_count > 0 ? ` (+${snapshot.new_msg_count} pesan baru)` : ""}
                </span>
              )}
            </section>

            <section className="settings-group">
              <span className="settings-field-label">Model AI</span>
              <CustomSelect
                value={selectedModelId}
                options={modelOptions}
                ariaLabel="Model AI"
                onChange={onSelectModel}
              />
            </section>

            <button
              type="button"
              role="switch"
              aria-checked={settings.auto_refine}
              className="ios-toggle-row"
              onClick={() => onUpdateSettings({ auto_refine: !settings.auto_refine })}
            >
              <span>Auto-refine setelah rekam</span>
              <span className={`ios-switch ${settings.auto_refine ? "checked" : ""}`} />
            </button>

            <section className="settings-row-2">
              <div className="settings-group">
                <span className="settings-field-label">Bahasa</span>
                <CustomSelect
                  compact
                  value={settings.language}
                  ariaLabel="Bahasa"
                  options={[
                    { value: "id", label: "ID + EN Campur" },
                    { value: "auto", label: "Auto-detect" },
                    { value: "en", label: "English" },
                  ]}
                  onChange={(val) =>
                    onUpdateSettings({ language: val as "id" | "auto" | "en" })
                  }
                />
              </div>

              <div className="settings-group">
                <span className="settings-field-label">Mikrofon</span>
                <CustomSelect
                  compact
                  value={settings.mic_device_id}
                  ariaLabel="Mikrofon"
                  options={micOptions}
                  onChange={(val) => onUpdateSettings({ mic_device_id: val })}
                />
              </div>
            </section>

            <section className="settings-group">
              <span className="settings-field-label">Model suara (Whisper)</span>
              <CustomSelect
                compact
                value={settings.whisper_model}
                ariaLabel="Model Whisper"
                options={[
                  { value: "large-v3-turbo", label: "large-v3-turbo (Akurat ID + EN)" },
                  { value: "small", label: "small (Ringan & cepat)" },
                ]}
                onChange={(val) =>
                  onUpdateSettings({
                    whisper_model: val as "small" | "large-v3-turbo",
                  })
                }
              />

              <div className="model-status-card">
                <div className="model-status-info">
                  <span
                    className={`model-status-dot ${isSelectedModelDownloaded ? "is-ready" : "is-missing"}`}
                  />
                  <div className="model-status-text">
                    <strong>
                      {isSelectedModelDownloaded ? "Tersedia offline" : "Belum diunduh"}
                    </strong>
                    <span>
                      {isSelectedModelDownloaded
                        ? isSelectedModelLoaded
                          ? `Aktif · ${sttStatus?.device?.toUpperCase() || "READY"}`
                          : `${settings.whisper_model} siap dimuat`
                        : `${settings.whisper_model} · ${modelSizeHint} (unduh sekali)`}
                    </span>
                  </div>
                </div>

                {!isSelectedModelDownloaded ? (
                  <button
                    type="button"
                    className="model-download-btn"
                    disabled={Boolean(sttStatus?.downloading)}
                    onClick={() => onDownloadModel(settings.whisper_model)}
                  >
                    <Download size={12} />
                    Unduh &amp; Aktifkan
                  </button>
                ) : !isSelectedModelLoaded ? (
                  <button
                    type="button"
                    className="mini-chip-btn"
                    disabled={Boolean(sttStatus?.downloading)}
                    onClick={() => onDownloadModel(settings.whisper_model)}
                  >
                    Aktifkan
                  </button>
                ) : (
                  <span className="model-active-badge">
                    <Check size={11} />
                    Aktif
                  </span>
                )}
              </div>
            </section>

            <div className="settings-divider" />

            <section className="settings-group">
              <span className="settings-field-label">Riwayat ({history.length})</span>
              {history.length === 0 ? (
                <div className="history-empty">Belum ada riwayat perintah.</div>
              ) : (
                <div className="history-list">
                  {history.slice(0, 15).map((item) => (
                    <article key={item.id} className="history-card">
                      <div className="history-card-meta">
                        <span className="history-style-tag">{item.style}</span>
                        <span>{item.created_at.slice(0, 16).replace("T", " ")}</span>
                      </div>
                      <p className="history-card-text">{item.refined_prompt}</p>
                      <div className="history-card-actions">
                        <button
                          type="button"
                          className="mini-chip-btn"
                          onClick={() => onLoadHistoryItem(item)}
                        >
                          Muat
                        </button>
                        <button
                          type="button"
                          className="mini-chip-btn"
                          onClick={() => void copyHistoryText(item)}
                        >
                          {copiedId === item.id ? <Check size={11} /> : <Copy size={11} />}
                          {copiedId === item.id ? "Disalin!" : "Salin"}
                        </button>
                        <button
                          type="button"
                          className="mini-chip-btn danger"
                          title="Hapus"
                          onClick={() => onDeleteHistoryItem(item.id)}
                        >
                          <Trash2 size={11} />
                        </button>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </div>
  );
}
