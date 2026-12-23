import { RotateCcw } from "lucide-react";

interface CommandEditorProps {
  value: string;
  onChange: (value: string) => void;
  shimmering: boolean;
  error: string | null;
  onDismissError: () => void;
  canRestoreRaw: boolean;
  onRestoreRaw: () => void;
  onFocusChange: (focused: boolean) => void;
}

export function CommandEditor({
  value,
  onChange,
  shimmering,
  error,
  onDismissError,
  canRestoreRaw,
  onRestoreRaw,
  onFocusChange,
}: CommandEditorProps) {
  return (
    <section className="command-section">
      <div className="command-header">
        <label htmlFor="pixa-command-input" className="command-label">
          Teks Perintah :
        </label>
        {canRestoreRaw && (
          <button
            type="button"
            className="restore-raw-chip"
            onClick={onRestoreRaw}
            title="Kembalikan transkrip mentah sebelum dirapikan"
          >
            <RotateCcw size={11} />
            Asli
          </button>
        )}
      </div>

      <div className={`command-box ${shimmering ? "is-shimmering" : ""}`}>
        <textarea
          id="pixa-command-input"
          className="command-textarea"
          placeholder="Tekan Voice (Ctrl+Shift+Space) untuk bicara, atau ketik perintahmu di sini..."
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onFocus={() => onFocusChange(true)}
          onBlur={() => onFocusChange(false)}
        />
        {shimmering && <div className="command-shimmer-overlay" aria-hidden="true" />}
      </div>

      {error && (
        <div className="command-error" role="alert" onClick={onDismissError}>
          {error}
        </div>
      )}
    </section>
  );
}
