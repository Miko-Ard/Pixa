import { memo, useEffect, useState } from "react";
import chibiBlack from "../../assets/mascots/chibi/chibi-black.webp";
import chibiCoral from "../../assets/mascots/chibi/chibi-coral.webp";
import chibiPink from "../../assets/mascots/chibi/chibi-pink.webp";
import chibiSky from "../../assets/mascots/chibi/chibi-sky.webp";
import chibiPeriwinkle from "../../assets/mascots/chibi/chibi-periwinkle.webp";
import chibiMint from "../../assets/mascots/chibi/chibi-mint.webp";
import chibiMidnight from "../../assets/mascots/chibi/chibi-midnight.webp";

const PRESET_MAP: Record<string, string> = {
  "#000000": chibiBlack,
  "#ff6b3d": chibiCoral,
  "#ff4fa3": chibiPink,
  "#38a1ff": chibiSky,
  "#7c72ff": chibiPeriwinkle,
  "#10b981": chibiMint,
  "#252d3d": chibiMidnight,
};

// In-memory cache for universal custom OKLCH-recolored data URLs
const customCache = new Map<string, string>();
let baseImagePromise: Promise<HTMLImageElement> | null = null;

function loadBaseImage(): Promise<HTMLImageElement> {
  if (!baseImagePromise) {
    baseImagePromise = new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = reject;
      img.src = chibiPeriwinkle;
    });
  }
  return baseImagePromise;
}

function srgbToLinear(c: number): number {
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

function linearToSrgb(c: number): number {
  const clamped = Math.max(0, Math.min(1, c));
  return clamped <= 0.0031308
    ? clamped * 12.92
    : 1.055 * Math.pow(clamped, 1 / 2.4) - 0.055;
}

function linearRgbToOklab(r: number, g: number, b: number): [number, number, number] {
  const l = Math.cbrt(Math.max(0, 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b));
  const m = Math.cbrt(Math.max(0, 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b));
  const s = Math.cbrt(Math.max(0, 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b));
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

function oklabToLinearRgb(L: number, a: number, b: number): [number, number, number] {
  const l_ = L + 0.3963377774 * a + 0.2158037573 * b;
  const m_ = L - 0.1055613458 * a - 0.0638541728 * b;
  const s_ = L - 0.0894841775 * a - 1.291485548 * b;
  const l = l_ * l_ * l_;
  const m = m_ * m_ * m_;
  const s = s_ * s_ * s_;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
}

function parseHexRgb(hex: string): [number, number, number] {
  let clean = hex.replace("#", "").trim();
  if (clean.length === 3) clean = clean.split("").map((c) => c + c).join("");
  const num = parseInt(clean, 16);
  if (Number.isNaN(num)) return [124, 114, 255];
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

async function recolorCustomHex(hex: string): Promise<string> {
  const key = hex.toLowerCase();
  const cached = customCache.get(key);
  if (cached) return cached;

  const img = await loadBaseImage();
  const size = 128; // crisp at 44-92px display size and 4x faster for live color dragging
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d");
  if (!ctx) return chibiPeriwinkle;

  ctx.drawImage(img, 0, 0, size, size);
  const imageData = ctx.getImageData(0, 0, size, size);
  const d = imageData.data;

  // Approximate canonical Periwinkle base median OKLCH
  const L_ref = 0.59;
  const C_ref = 0.22;

  const [tr, tg, tb] = parseHexRgb(key);
  const [L_tgt, a_tgt, b_tgt] = linearRgbToOklab(
    srgbToLinear(tr / 255),
    srgbToLinear(tg / 255),
    srgbToLinear(tb / 255)
  );
  const C_tgt = Math.hypot(a_tgt, b_tgt);
  const h_tgt = Math.atan2(b_tgt, a_tgt);
  const cosH = Math.cos(h_tgt);
  const sinH = Math.sin(h_tgt);
  const isDark = L_tgt < 0.42;

  for (let i = 0; i < d.length; i += 4) {
    const a = d[i + 3];
    if (a === 0) continue;
    const [L, oa, ob] = linearRgbToOklab(
      srgbToLinear(d[i] / 255),
      srgbToLinear(d[i + 1] / 255),
      srgbToLinear(d[i + 2] / 255)
    );
    const C = Math.hypot(oa, ob);
    const dL = L - L_ref;
    const baseL = isDark ? Math.max(0.24, L_tgt + 0.05) : L_tgt;
    const L_new = isDark
      ? Math.max(0.11, Math.min(0.88, baseL + dL * 2.1))
      : Math.max(0.06, Math.min(0.96, baseL + dL * 0.95));
    const C_new = Math.max(0, Math.min(isDark ? 0.14 : 0.34, C * (C_tgt / C_ref)));
    const [rl, gl, bl] = oklabToLinearRgb(L_new, C_new * cosH, C_new * sinH);
    d[i] = Math.round(linearToSrgb(rl) * 255);
    d[i + 1] = Math.round(linearToSrgb(gl) * 255);
    d[i + 2] = Math.round(linearToSrgb(bl) * 255);
  }

  ctx.putImageData(imageData, 0, 0);
  const url = canvas.toDataURL("image/png");
  if (customCache.size > 24) {
    const firstKey = customCache.keys().next().value;
    if (firstKey) customCache.delete(firstKey);
  }
  customCache.set(key, url);
  return url;
}

interface Chibi3DRendererProps {
  color: string;
  size: number;
  glowColor: string;
  isListening: boolean;
}

export const Chibi3DRenderer = memo(function Chibi3DRenderer({
  color,
  size,
  glowColor,
  isListening,
}: Chibi3DRendererProps) {
  const key = (color || "#000000").toLowerCase();
  const presetSrc = PRESET_MAP[key];
  const immediateSrc = presetSrc || customCache.get(key);
  const [src, setSrc] = useState<string>(immediateSrc || chibiBlack);

  useEffect(() => {
    const syncSrc = PRESET_MAP[key] || customCache.get(key);
    if (syncSrc) {
      setSrc(syncSrc);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(() => {
      void recolorCustomHex(key).then((url) => {
        if (!cancelled) setSrc(url);
      });
    }, 60);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [key]);

  return (
    <img
      src={src}
      alt="Pixa Chibi 3D"
      width={size}
      height={size}
      draggable={false}
      style={{
        display: "block",
        width: "100%",
        height: "100%",
        objectFit: "contain",
        pointerEvents: "none",
        userSelect: "none",
        filter: isListening
          ? `drop-shadow(0 0 10px ${glowColor})`
          : `drop-shadow(0 4px 8px rgba(0, 0, 0, 0.22))`,
      }}
    />
  );
});
