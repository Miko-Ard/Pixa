import { AlertCircle, CheckCircle2, RotateCcw } from "lucide-react";
import { PixaMascot } from "./PixaMascot";
import { deriveMascotPalette } from "../utils/colorTheme";
import type { SettingsModel, STTStatusResponse } from "../types";

interface ModelDownloadOverlayProps {
  settings: SettingsModel;
  sttStatus: STTStatusResponse;
  onRetry: (modelName: "small" | "large-v3-turbo") => void;
  onDismiss: () => void;
}

function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return "0 MB";
  const mb = bytes / (1024 * 1024);
  if (mb >= 1024) {
    return `${(mb / 1024).toFixed(2)} GB`;
  }
  return `${mb.toFixed(mb >= 100 ? 0 : 1)} MB`;
}

export function ModelDownloadOverlay({
  settings,
  sttStatus,
  onRetry,
  onDismiss,
}: ModelDownloadOverlayProps) {
  const stage = sttStatus.download_stage;
  const targetModel: "small" | "large-v3-turbo" =
    sttStatus.download_model === "small" ? "small" : settings.whisper_model;
  const progress = Math.max(0, Math.min(100, sttStatus.download_progress || 0));
  const isIndeterminate = stage === "downloading" && sttStatus.total_bytes <= 0 && progress < 1;

  const palette = deriveMascotPalette(settings.mascot_color, settings.theme);

  const title =
    stage === "ready"
      ? "Model Aktif & Siap!"
      : stage === "loading"
        ? "Mengaktifkan Model…"
        : stage === "error"
          ? "Gagal Mengunduh Model"
          : "Mengunduh Model Suara…";

  const subtitle =
    stage === "ready"
      ? `Model ${targetModel} sudah aktif otomatis dan siap dipakai.`
      : stage === "loading"
        ? "Memuat model ke GPU/CPU agar langsung siap merekam…"
        : stage === "error"
          ? "Pastikan koneksi internet stabil lalu coba unduh ulang."
          : "Hanya diunduh sekali dan tersimpan offline. Setelah selesai model langsung aktif otomatis.";

  return (
    <div
      className="pixa-overlay-backdrop is-download"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div className="download-card">
        <div
          className="onboarding-hero is-compact"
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
            size={76}
            state={stage === "ready" ? "happy" : stage === "error" ? "idle" : "thinking"}
            interactive={false}
          />
          <span className="download-model-pill">
            {stage === "ready" && <CheckCircle2 size={12} />}
            {stage === "error" && <AlertCircle size={12} />}
            {targetModel}
          </span>
        </div>

        <div className="download-body">
          <h3 className="onboarding-title">{title}</h3>
          <p className="onboarding-desc">{subtitle}</p>

          {stage !== "error" && (
            <div className="download-progress-wrap">
              <div className="download-progress-track">
                <div
                  className={`download-progress-fill ${stage === "ready" ? "is-ready" : ""} ${isIndeterminate ? "is-indeterminate" : ""}`}
                  style={isIndeterminate ? undefined : { width: `${Math.max(4, progress)}%` }}
                />
              </div>
              <div className="download-meta-row">
                <span>
                  {stage === "loading"
                    ? "Memuat ke memori…"
                    : sttStatus.total_bytes > 0
                      ? `${formatBytes(sttStatus.downloaded_bytes)} / ${formatBytes(sttStatus.total_bytes)}`
                      : stage === "ready"
                        ? "Selesai"
                        : "Menyiapkan unduhan…"}
                </span>
                <strong className="download-pct">{Math.round(progress)}%</strong>
              </div>
            </div>
          )}

          {stage === "error" && sttStatus.download_error && (
            <div className="download-error-box">{sttStatus.download_error}</div>
          )}
        </div>

        {stage === "error" && (
          <div className="onboarding-footer">
            <button type="button" className="onboarding-btn-secondary" onClick={onDismiss}>
              Tutup
            </button>
            <button
              type="button"
              className="onboarding-btn-primary"
              onClick={() => onRetry(targetModel)}
            >
              <RotateCcw size={13} />
              Coba Lagi
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
