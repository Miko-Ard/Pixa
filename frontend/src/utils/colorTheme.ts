export interface MascotPreset {
  id: string;
  label: string;
  color: string;
  gradient: string;
}

export const MASCOT_PRESETS: MascotPreset[] = [
  {
    id: "obsidian",
    label: "Obsidian Black",
    color: "#000000",
    gradient: "linear-gradient(135deg, #4A505C 0%, #090B0E 100%)",
  },
  {
    id: "coral",
    label: "Coral Flame",
    color: "#FF6B3D",
    gradient: "linear-gradient(135deg, #FF9A62 0%, #FF5A2A 100%)",
  },
  {
    id: "pink",
    label: "Pixa Pink",
    color: "#FF4FA3",
    gradient: "linear-gradient(135deg, #FF8EC7 0%, #FF3B95 100%)",
  },
  {
    id: "sky",
    label: "Sky Pulse",
    color: "#38A1FF",
    gradient: "linear-gradient(135deg, #74C6FF 0%, #2575FC 100%)",
  },
  {
    id: "periwinkle",
    label: "Periwinkle",
    color: "#7C72FF",
    gradient: "linear-gradient(135deg, #B2AAFF 0%, #635BFF 100%)",
  },
  {
    id: "mint",
    label: "Mint Glow",
    color: "#10B981",
    gradient: "linear-gradient(135deg, #5EEAD4 0%, #059669 100%)",
  },
  {
    id: "midnight",
    label: "Midnight Ink",
    color: "#252D3D",
    gradient: "linear-gradient(135deg, #4B5568 0%, #171C26 100%)",
  },
];

export interface HSL {
  h: number;
  s: number;
  l: number;
}

export function hexToHsl(hex: string): HSL {
  let clean = (hex || "#000000").replace("#", "").trim();
  if (clean.length === 3) {
    clean = clean
      .split("")
      .map((c) => c + c)
      .join("");
  }
  const num = parseInt(clean, 16);
  const r = Number.isNaN(num) ? 0 : ((num >> 16) & 255) / 255;
  const g = Number.isNaN(num) ? 0 : ((num >> 8) & 255) / 255;
  const b = Number.isNaN(num) ? 0 : (num & 255) / 255;

  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  let h = 0;
  let s = 0;
  const l = (max + min) / 2;

  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    switch (max) {
      case r:
        h = (g - b) / d + (g < b ? 6 : 0);
        break;
      case g:
        h = (b - r) / d + 2;
        break;
      default:
        h = (r - g) / d + 4;
        break;
    }
    h *= 60;
  }

  return { h: Math.round(h), s: Math.round(s * 100), l: Math.round(l * 100) };
}

export function hsla(h: number, s: number, l: number, a = 1): string {
  const hue = ((h % 360) + 360) % 360;
  const sat = Math.max(0, Math.min(100, s));
  const lig = Math.max(0, Math.min(100, l));
  return `hsla(${hue}, ${sat}%, ${lig}%, ${a})`;
}

export interface MascotPalette {
  // 3D mascot stops
  highlight: string;
  mid: string;
  deep: string;
  rim: string;
  glow: string;
  accent: string;
  // Aurora mesh gradient stops for Hero Card
  surfaceBase: string;
  mesh1: string;
  mesh2: string;
  mesh3: string;
  mesh4: string;
  cardInk: string;
  cardMuted: string;
  pillBg: string;
  pillBorder: string;
  pillText: string;
}

export function deriveMascotPalette(hex: string, theme: "light" | "dark"): MascotPalette {
  const { h, s, l } = hexToHsl(hex);
  const isNeutral = s < 14;
  const isPureGray = s < 4;
  // Use cool neutral slate hue (220) instead of red (0) for pure grayscale/black mascots
  const hEff = isPureGray ? 220 : h;

  const isDarkColor = isNeutral || l < 30;

  // Plush 3D flame stops (extra luminous highlight contrast for dark/black mascots)
  const bodySat = isPureGray ? 0 : Math.min(28, s + 6);
  const highlight = isDarkColor
    ? hsla(hEff, isPureGray ? 0 : Math.min(24, s + 8), Math.min(82, Math.max(46, l + 46)))
    : hsla(hEff - 8, Math.min(100, s + 8), Math.min(86, l + 24));
  const mid = isDarkColor
    ? hsla(hEff, bodySat, Math.max(16, Math.min(34, l + 16)))
    : hsla(hEff, Math.min(100, s + 4), Math.max(24, Math.min(62, l)));
  const deep = isDarkColor
    ? hsla(hEff, isPureGray ? 0 : Math.min(24, s + 6), Math.max(5, l + 2))
    : hsla(hEff + 12, Math.min(100, s + 10), Math.max(22, l - 18));
  const rim = isDarkColor
    ? hsla(hEff, isPureGray ? 0 : Math.min(20, s + 4), 92, 0.76)
    : hsla(hEff - 14, Math.min(100, s + 10), Math.min(94, l + 34), 0.92);
  const glow = isPureGray
    ? theme === "dark"
      ? "rgba(210, 218, 232, 0.34)"
      : "rgba(30, 36, 48, 0.28)"
    : hsla(hEff, Math.min(95, s + 6), Math.min(66, l + 10), theme === "dark" ? 0.5 : 0.38);
  const accent = isNeutral
    ? theme === "dark"
      ? "#A3B1C6"
      : "#1E2430"
    : hsla(hEff, Math.min(96, s + 6), theme === "dark" ? Math.min(72, l + 12) : Math.max(46, Math.min(58, l)));

  if (theme === "dark") {
    return {
      highlight,
      mid,
      deep,
      rim,
      glow,
      accent,
      surfaceBase: isPureGray ? "#0E1015" : hsla(hEff, Math.min(36, s), 9),
      mesh1: isPureGray ? "rgba(110, 122, 146, 0.36)" : hsla(hEff, Math.min(94, s + 12), Math.max(38, Math.min(58, l)), 0.8),
      mesh2: isPureGray ? "rgba(56, 64, 80, 0.52)" : hsla(hEff + 28, Math.min(90, s + 8), 48, 0.62),
      mesh3: isPureGray ? "rgba(148, 160, 184, 0.24)" : hsla(hEff - 30, Math.min(92, s + 10), 54, 0.54),
      mesh4: isPureGray ? "rgba(20, 24, 32, 0.88)" : hsla(hEff + 14, Math.min(68, s), 16, 0.85),
      cardInk: "#FFFFFF",
      cardMuted: "rgba(255, 255, 255, 0.74)",
      pillBg: isNeutral
        ? "#262B36"
        : hsla(hEff, Math.min(92, s + 6), Math.max(42, Math.min(56, l)), 0.96),
      pillBorder: "rgba(255, 255, 255, 0.2)",
      pillText: "#FFFFFF",
    };
  }

  // White Mode: dreamy pastel aurora mesh inspired by Figma media 1 & 2
  const meshSat = isNeutral ? 14 : Math.min(96, s + 8);
  return {
    highlight,
    mid,
    deep,
    rim,
    glow,
    accent,
    surfaceBase: isPureGray ? "#F4F5F8" : hsla(hEff, isNeutral ? 10 : 42, 97),
    mesh1: isPureGray ? "rgba(182, 190, 206, 0.62)" : hsla(hEff, meshSat, 64, 0.82),
    mesh2: isPureGray ? "rgba(214, 220, 232, 0.72)" : hsla(hEff + 24, Math.min(92, meshSat), 76, 0.68),
    mesh3: isPureGray ? "rgba(154, 164, 182, 0.44)" : hsla(hEff - 26, Math.min(90, meshSat), 82, 0.58),
    mesh4: isPureGray ? "rgba(250, 251, 253, 0.94)" : hsla(hEff - 6, isNeutral ? 8 : 50, 98, 0.92),
    cardInk: "#151821",
    cardMuted: "rgba(21, 24, 33, 0.68)",
    pillBg: isNeutral ? "#181B22" : hsla(hEff, Math.min(90, s + 6), Math.max(46, Math.min(62, l)), 0.92),
    pillBorder: "rgba(255, 255, 255, 0.7)",
    pillText: "#FFFFFF",
  };
}
