import { Check, Copy, Loader2, Mic, Sparkles, Square } from "lucide-react";

interface FloatingDockProps {
  recording: boolean;
  transcribing: boolean;
  refining: boolean;
  durationSeconds: number;
  levels: number[];
  copied: boolean;
  hasText: boolean;
  onRefine: () => void;
  onToggleRecord: () => void;
  onCopy: () => void;
}

function formatTimer(sec: number): string {
  const whole = Math.max(0, Math.floor(sec));
  const mm = String(Math.floor(whole / 60)).padStart(2, "0");
  const ss = String(whole % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

export function FloatingDock({
  recording,
  transcribing,
  refining,
  durationSeconds,
  levels,
  copied,
  hasText,
  onRefine,
  onToggleRecord,
  onCopy,
}: FloatingDockProps) {
  const miniBars = levels.slice(-5);

  return (
    <div className="dock-container">
      <nav className="floating-dock" aria-label="Aksi utama Pixa">
        {/* 1. Rapikan */}
        <button
          type="button"
          className="dock-btn"
          disabled={!hasText || refining || transcribing || recording}
          onClick={onRefine}
          title="Rapikan perintah dengan konteks sesi"
        >
          <span className="dock-icon">
            {refining ? <Loader2 size={18} className="spin" /> : <Sparkles size={18} strokeWidth={1.9} />}
          </span>
          <span className="dock-label">{refining ? "Rapikan..." : "Rapikan"}</span>
        </button>

        {/* 2. Voice */}
        <button
          type="button"
          className={`dock-btn dock-btn-voice ${recording ? "is-recording" : ""}`}
          disabled={transcribing}
          onClick={onToggleRecord}
          title="Rekam suara (Ctrl+Shift+Space)"
        >
          <span className="dock-icon dock-icon-voice">
            {transcribing ? (
              <Loader2 size={18} className="spin" />
            ) : recording ? (
              <span className="dock-wave-wrap">
                {miniBars.map((lvl, idx) => (
                  <span
                    key={idx}
                    className="dock-wave-bar"
                    style={{ height: `${Math.max(4, Math.round(lvl * 16))}px` }}
                  />
                ))}
                <Square size={10} fill="currentColor" className="dock-stop-dot" />
              </span>
            ) : (
              <Mic size={19} strokeWidth={2} />
            )}
          </span>
          <span className="dock-label">
            {transcribing ? "Proses..." : recording ? formatTimer(durationSeconds) : "Voice"}
          </span>
        </button>

        {/* 3. Salin */}
        <button
          type="button"
          className={`dock-btn ${copied ? "is-copied" : ""}`}
          disabled={!hasText}
          onClick={onCopy}
          title="Salin hasil perintah ke clipboard"
        >
          <span className="dock-icon">
            {copied ? <Check size={18} strokeWidth={2.2} /> : <Copy size={18} strokeWidth={1.9} />}
          </span>
          <span className="dock-label">{copied ? "Disalin!" : "Salin"}</span>
        </button>
      </nav>
    </div>
  );
}
