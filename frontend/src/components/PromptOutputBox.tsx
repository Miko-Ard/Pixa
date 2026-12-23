import { useState } from "react";
import { Check, Copy } from "lucide-react";

interface PromptOutputBoxProps {
  value: string;
  onChange: (value: string) => void;
  tokensSaved: boolean | null;
}

export function PromptOutputBox({
  value,
  onChange,
  tokensSaved,
}: PromptOutputBoxProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    if (!value.trim()) return;
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = value;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    }
  };

  return (
    <section className="editor-card grow">
      <div className="editor-header">
        <span className="editor-title">
          Hasil prompt siap tempel
          {tokensSaved === true && (
            <span className="status-badge status-synced" style={{ fontSize: "10.5px" }}>
              Cache hit
            </span>
          )}
        </span>

        <button
          type="button"
          className={`btn-secondary ${copied ? "copied" : ""}`}
          disabled={!value.trim()}
          onClick={handleCopy}
        >
          {copied ? <Check size={13} /> : <Copy size={13} />}
          {copied ? "Copied!" : "Copy"}
        </button>
      </div>

      <textarea
        className="editor-textarea"
        placeholder="Prompt yang sudah dirapikan dan selaras dengan konteks Antigravity CLI akan muncul di sini."
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
    </section>
  );
}
