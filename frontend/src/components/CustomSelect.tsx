import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown } from "lucide-react";

export interface CustomSelectOption {
  value: string;
  label: string;
  sublabel?: string;
}

interface CustomSelectProps {
  value: string;
  options: CustomSelectOption[];
  onChange: (value: string) => void;
  placeholder?: string;
  ariaLabel?: string;
  compact?: boolean;
}

/**
 * Sleek custom popover dropdown replacing native HTML <select>.
 */
export function CustomSelect({
  value,
  options,
  onChange,
  placeholder = "Pilih...",
  ariaLabel,
  compact = false,
}: CustomSelectProps) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.stopPropagation();
        setOpen(false);
      }
    };
    window.addEventListener("mousedown", onDown);
    window.addEventListener("keydown", onKey, true);
    return () => {
      window.removeEventListener("mousedown", onDown);
      window.removeEventListener("keydown", onKey, true);
    };
  }, [open]);

  const active = options.find((o) => o.value === value);

  return (
    <div className={`cselect-wrap ${compact ? "is-compact" : ""}`} ref={wrapRef}>
      <button
        type="button"
        className={`cselect-trigger ${open ? "is-open" : ""}`}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={ariaLabel}
        onClick={() => setOpen((v) => !v)}
      >
        <span className="cselect-value">{active?.label ?? placeholder}</span>
        <ChevronDown size={14} className={`cselect-chevron ${open ? "rotated" : ""}`} />
      </button>

      {open && (
        <div className="cselect-menu" role="listbox" aria-label={ariaLabel}>
          {options.length === 0 ? (
            <div className="cselect-empty">Tidak ada pilihan</div>
          ) : (
            options.map((opt) => {
              const selected = opt.value === value;
              return (
                <button
                  key={opt.value}
                  type="button"
                  role="option"
                  aria-selected={selected}
                  className={`cselect-option ${selected ? "selected" : ""}`}
                  onClick={() => {
                    onChange(opt.value);
                    setOpen(false);
                  }}
                >
                  <div className="cselect-opt-text">
                    <span className="cselect-opt-label">{opt.label}</span>
                    {opt.sublabel && <span className="cselect-opt-sub">{opt.sublabel}</span>}
                  </div>
                  {selected && <Check size={13} className="cselect-check" />}
                </button>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
