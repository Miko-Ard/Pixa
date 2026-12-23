import { useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, Download, Mic, Sparkles, Wand2 } from "lucide-react";
import { PixaMascot } from "./PixaMascot";
import { deriveMascotPalette } from "../utils/colorTheme";
import type { SettingsModel, STTStatusResponse } from "../types";

interface OnboardingOverlayProps {
  settings: SettingsModel;
  sttStatus: STTStatusResponse | null;
  onSkip: () => void;
  onGoToModelDownload: () => void;
  onComplete: () => void;
}

interface TutorialStep {
  title: string;
  desc: string;
  badge: string;
  mascotState: "happy" | "listening" | "thinking" | "idle";
  icon: typeof Sparkles;
}

const STEPS: TutorialStep[] = [
  {
    title: "Selamat Datang di Pixa",
    desc: "Asisten suara-ke-prompt yang menempel rapi di tepi layar. Arahkan kursor ke tepi untuk membuka otomatis, atau aktifkan Pin agar tetap terbuka.",
    badge: "Langkah 1 dari 4",
    mascotState: "happy",
    icon: Sparkles,
  },
  {
    title: "Bicara Langsung, Prompt Rapi",
    desc: "Klik tombol Voice atau tekan Ctrl+Shift+Space untuk dikte Bahasa Indonesia + Inggris campur. Pixa merapikannya menjadi prompt siap salin.",
    badge: "Langkah 2 dari 4",
    mascotState: "listening",
    icon: Mic,
  },
  {
    title: "Konteks Sesi & Gaya Bahasa",
    desc: "Pixa sinkron dengan sesi Antigravity yang aktif. Pilih gaya Singkat, Detail, atau Bug langsung dari kartu utama sesuai kebutuhanmu.",
    badge: "Langkah 3 dari 4",
    mascotState: "thinking",
    icon: Wand2,
  },
  {
    title: "Siapkan Model Suara Lokal",
    desc: "Pixa memakai faster-whisper offline yang cukup diunduh sekali di Pengaturan → AI & Suara. Setelah selesai, model langsung aktif otomatis.",
    badge: "Langkah 4 dari 4",
    mascotState: "idle",
    icon: Download,
  },
];

export function OnboardingOverlay({
  settings,
  sttStatus,
  onSkip,
  onGoToModelDownload,
  onComplete,
}: OnboardingOverlayProps) {
  const [stepIndex, setStepIndex] = useState(0);
  const step = STEPS[stepIndex];
  const isLast = stepIndex === STEPS.length - 1;
  const Icon = step.icon;

  const palette = deriveMascotPalette(settings.mascot_color, settings.theme);
  const activeModelDownloaded = Boolean(
    sttStatus?.downloaded_models?.[settings.whisper_model] ??
      sttStatus?.active_model_downloaded
  );

  return (
    <div
      className="pixa-overlay-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label="Tutorial Awal Pixa"
    >
      <div className="onboarding-card">
        <div className="onboarding-top">
          <div className="onboarding-dots" aria-hidden="true">
            {STEPS.map((s, idx) => (
              <span
                key={s.title}
                className={`onboarding-dot ${idx === stepIndex ? "is-active" : idx < stepIndex ? "is-done" : ""}`}
              />
            ))}
          </div>
          <button type="button" className="onboarding-skip-btn" onClick={onSkip}>
            Skip
          </button>
        </div>

        <div
          className="onboarding-hero"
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
            size={82}
            state={step.mascotState}
            interactive={false}
          />
          <span className="onboarding-step-pill">
            <Icon size={12} />
            {step.badge}
          </span>
        </div>

        <div className="onboarding-body">
          <h3 className="onboarding-title">{step.title}</h3>
          <p className="onboarding-desc">{step.desc}</p>

          {isLast && (
            <div
              className={`onboarding-model-note ${activeModelDownloaded ? "is-ready" : "is-missing"}`}
            >
              {activeModelDownloaded ? (
                <>
                  <CheckCircle2 size={14} />
                  <span>
                    Model <strong>{settings.whisper_model}</strong> sudah tersedia offline.
                  </span>
                </>
              ) : (
                <>
                  <Download size={14} />
                  <span>
                    Model <strong>{settings.whisper_model}</strong> belum diunduh. Unduh sekali
                    agar dikte suara siap dipakai.
                  </span>
                </>
              )}
            </div>
          )}
        </div>

        <div className="onboarding-footer">
          {stepIndex > 0 ? (
            <button
              type="button"
              className="onboarding-btn-secondary"
              onClick={() => setStepIndex((i) => Math.max(0, i - 1))}
            >
              <ArrowLeft size={13} />
              Kembali
            </button>
          ) : (
            <span />
          )}

          {!isLast ? (
            <button
              type="button"
              className="onboarding-btn-primary"
              onClick={() => setStepIndex((i) => Math.min(STEPS.length - 1, i + 1))}
            >
              Next
              <ArrowRight size={13} />
            </button>
          ) : activeModelDownloaded ? (
            <button type="button" className="onboarding-btn-primary" onClick={onComplete}>
              Mulai Pakai Pixa
            </button>
          ) : (
            <div className="onboarding-final-actions">
              <button type="button" className="onboarding-btn-secondary" onClick={onComplete}>
                Nanti Saja
              </button>
              <button
                type="button"
                className="onboarding-btn-primary"
                onClick={onGoToModelDownload}
              >
                <Download size={13} />
                Ke Pengaturan &amp; Unduh
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
