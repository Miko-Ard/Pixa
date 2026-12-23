import { Loader2, Sparkles } from "lucide-react";

interface TranscriptBoxProps {
  value: string;
  onChange: (value: string) => void;
  autoRefine: boolean;
  onToggleAutoRefine: (next: boolean) => void;
  refining: boolean;
  transcribing: boolean;
  onRefine: () => void;
}

export function TranscriptBox({
  value,
  onChange,
  autoRefine,
  onToggleAutoRefine,
  refining,
  transcribing,
  onRefine,
}: TranscriptBoxProps) {
  return (
    <section className="editor-card">
      <div className="editor-header">
        <span className="editor-title">
          Transkrip suara
          {transcribing && <Loader2 size={12} className="spin" />}
        </span>

        <div className="editor-actions">
          <label className="toggle-label">
            <input
              type="checkbox"
              checked={autoRefine}
              onChange={(e) => onToggleAutoRefine(e.target.checked)}
            />
            Auto-refine
          </label>
          <button
            type="button"
            className="btn-primary"
            disabled={!value.trim() || refining || transcribing}
            onClick={onRefine}
          >
            {refining ? <Loader2 size={13} className="spin" /> : <Sparkles size={13} />}
            Refine Prompt
          </button>
        </div>
      </div>

      <textarea
        className="editor-textarea"
        placeholder="Tekan Record (atau Ctrl+Shift+Space), bicara bebas, lalu tekan Stop. Kamu juga bisa mengetik atau mengoreksi transkrip di sini."
        value={value}
        onChange={(e) => onChange(e.target.value)}
        rows={4}
      />
    </section>
  );
}
