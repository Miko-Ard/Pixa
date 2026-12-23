import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { ChevronDown, Settings } from "lucide-react";
import { PixaMascot } from "./PixaMascot";
import { deriveMascotPalette } from "../utils/colorTheme";
import type { MascotEyeStyle, MascotType, PromptStyleType, ThemeMode } from "../types";

interface HeroCardProps {
  contextTitle: string;
  modelName: string;
  style: PromptStyleType;
  onSelectStyle: (style: PromptStyleType) => void;
  onOpenSettings: () => void;
  mascotType: MascotType;
  mascotColor: string;
  mascotEyeStyle: MascotEyeStyle;
  theme: ThemeMode;
  mascotState: "idle" | "listening" | "thinking" | "happy" | "sleeping";
  rmsLevel: number;
}

const STYLE_OPTIONS: { value: PromptStyleType; label: string; desc: string }[] = [
  { value: "singkat", label: "Singkat", desc: "Langsung ke inti masalah" },
  { value: "teknis_detail", label: "Detail", desc: "Lebih lengkap & terstruktur" },
  { value: "bug_report", label: "Bug", desc: "Rapi untuk laporan error" },
];

/**
 * Generates an exact rounded-rectangle SVG path with a TRUE inverted top-right
 * corner cut-out (concave fillets) so Liquid Glass never shows a fake opaque patch.
 */
function buildCutoutPath(w: number, h: number): string {
  const R = 26; // outer card corner radius
  const cw = 54; // alcove width
  const ch = 54; // alcove height
  const f = 18; // concave fillet radius entering the alcove
  const ir = 24; // inner rounded corner of the alcove
  const right = Math.max(cw + R + f, w);

  return [
    `M ${R} 0`,
    `L ${right - cw - f} 0`,
    `A ${f} ${f} 0 0 1 ${right - cw} ${f}`,
    `L ${right - cw} ${ch - ir}`,
    `A ${ir} ${ir} 0 0 0 ${right - cw + ir} ${ch}`,
    `L ${right - f} ${ch}`,
    `A ${f} ${f} 0 0 1 ${right} ${ch + f}`,
    `L ${right} ${h - R}`,
    `A ${R} ${R} 0 0 1 ${right - R} ${h}`,
    `L ${R} ${h}`,
    `A ${R} ${R} 0 0 1 0 ${h - R}`,
    `L 0 ${R}`,
    `A ${R} ${R} 0 0 1 ${R} 0`,
    "Z",
  ].join(" ");
}

export function HeroCard({
  contextTitle,
  modelName,
  style,
  onSelectStyle,
  onOpenSettings,
  mascotType,
  mascotColor,
  mascotEyeStyle,
  theme,
  mascotState,
  rmsLevel,
}: HeroCardProps) {
  const clipId = `hero-cutout-${useId().replace(/:/g, "")}`;
  const [menuOpen, setMenuOpen] = useState(false);
  const [cardSize, setCardSize] = useState({ w: 376, h: 148 });
  const cardRef = useRef<HTMLDivElement | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);
  const palette = deriveMascotPalette(mascotColor, theme);

  useLayoutEffect(() => {
    const el = cardRef.current;
    if (!el) return;
    const measure = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 40 && rect.height > 40) {
        setCardSize({ w: Math.round(rect.width), h: Math.round(rect.height) });
      }
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const onDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    window.addEventListener("mousedown", onDown);
    return () => window.removeEventListener("mousedown", onDown);
  }, [menuOpen]);

  const activeStyle = STYLE_OPTIONS.find((o) => o.value === style) ?? STYLE_OPTIONS[0];
  const clipPathD = buildCutoutPath(cardSize.w, cardSize.h);

  return (
    <section
      className="hero-card-wrap"
      style={
        {
          "--mesh-base": palette.surfaceBase,
          "--mesh-1": palette.mesh1,
          "--mesh-2": palette.mesh2,
          "--mesh-3": palette.mesh3,
          "--mesh-4": palette.mesh4,
          "--hero-ink": palette.cardInk,
          "--hero-muted": palette.cardMuted,
          "--hero-accent": palette.accent,
          "--hero-pill-bg": palette.pillBg,
          "--hero-pill-border": palette.pillBorder,
          "--hero-pill-text": palette.pillText,
        } as React.CSSProperties
      }
    >
      {/* Inline SVG clipPath definition for genuine transparent top-right alcove cut-out */}
      <svg
        width="0"
        height="0"
        aria-hidden="true"
        style={{ position: "absolute", pointerEvents: "none" }}
      >
        <defs>
          <clipPath id={clipId} clipPathUnits="userSpaceOnUse">
            <path d={clipPathD} />
          </clipPath>
        </defs>
      </svg>

      {/* Mesh gradient hero card genuinely clipped around the Settings alcove */}
      <div
        ref={cardRef}
        className="hero-card"
        style={{ clipPath: `url(#${clipId})`, WebkitClipPath: `url(#${clipId})` }}
      >
        <div className="hero-mesh" aria-hidden="true">
          <span className="mesh-blob mesh-blob-1" />
          <span className="mesh-blob mesh-blob-2" />
          <span className="mesh-blob mesh-blob-3" />
          <span className="mesh-blob mesh-blob-4" />
        </div>

        <div className="hero-content">
          <div className="hero-mascot-slot">
            <PixaMascot
              mascotType={mascotType}
              color={mascotColor}
              eyeStyle={mascotEyeStyle}
              theme={theme}
              size={92}
              state={mascotState}
              rmsLevel={rmsLevel}
            />
          </div>

          <div className="hero-text">
            <span className="hero-label">Current Context</span>
            <h1 className="hero-title" title={contextTitle}>
              {contextTitle}
            </h1>
            <span className="hero-model" title={modelName}>
              {modelName}
            </span>
          </div>
        </div>
      </div>

      {/* Settings button floating cleanly inside the truly empty alcove */}
      <button
        type="button"
        className="hero-settings-btn"
        title="Maskot & Pengaturan"
        aria-label="Maskot & Pengaturan"
        onClick={onOpenSettings}
      >
        <Settings size={23} strokeWidth={1.9} />
      </button>

      {/* Single style dropdown pill at bottom-right corner */}
      <div className="hero-style-anchor" ref={menuRef}>
        <button
          type="button"
          className="hero-style-pill"
          aria-haspopup="listbox"
          aria-expanded={menuOpen}
          onClick={() => setMenuOpen((v) => !v)}
        >
          <span>{activeStyle.label}</span>
          <ChevronDown size={13} className={menuOpen ? "rotated" : ""} />
        </button>

        {menuOpen && (
          <div className="hero-style-menu" role="listbox" aria-label="Pilih gaya bahasa">
            {STYLE_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                role="option"
                aria-selected={opt.value === style}
                className={`style-menu-item ${opt.value === style ? "active" : ""}`}
                onClick={() => {
                  onSelectStyle(opt.value);
                  setMenuOpen(false);
                }}
              >
                <span className="style-menu-label">{opt.label}</span>
                <span className="style-menu-desc">{opt.desc}</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
