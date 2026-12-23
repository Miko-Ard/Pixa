import { Loader2, Mic, Square } from "lucide-react";

interface RecorderPanelProps {
  recording: boolean;
  transcribing: boolean;
  durationSeconds: number;
  levels: number[];
  hotkey: string;
  onToggleRecord: () => void;
}

function formatTimer(sec: number): string {
  const whole = Math.max(0, Math.floor(sec));
  const mm = String(Math.floor(whole / 60)).padStart(2, "0");
  const ss = String(whole % 60).padStart(2, "0");
  return `${mm}:${ss}`;
}

export function RecorderPanel({
  recording,
  transcribing,
  durationSeconds,
  levels,
  hotkey,
  onToggleRecord,
}: RecorderPanelProps) {
  const displayLevels = levels.length === 24 ? levels : Array(24).fill(0);

  return (
    <section className={`recorder-panel ${recording ? "recording" : ""}`}>
      <button
        type="button"
        className={`record-btn ${recording ? "is-recording" : ""}`}
        onClick={onToggleRecord}
        disabled={transcribing}
      >
        {transcribing ? (
          <>
            <Loader2 size={15} className="spin" />
            Proses...
          </>
        ) : recording ? (
          <>
            <Square size={13} fill="currentColor" />
            Stop
          </>
        ) : (
          <>
            <Mic size={15} />
            Record
          </>
        )}
      </button>

      <div className={`waveform ${recording ? "active" : ""}`} aria-hidden="true">
        {displayLevels.map((lvl, idx) => {
          const heightPx = recording ? Math.max(4, Math.round(lvl * 30)) : 4;
          return <span key={idx} className="wave-bar" style={{ height: `${heightPx}px` }} />;
        })}
      </div>

      <div className="recorder-meta">
        <span className="timer-text">{formatTimer(durationSeconds)}</span>
        <span className="hotkey-hint">{hotkey}</span>
      </div>
    </section>
  );
}
