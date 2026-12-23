import { useEffect, useId, useMemo, useRef, useState } from "react";
import { deriveMascotPalette } from "../utils/colorTheme";
import { Chibi3DRenderer } from "./mascot/Chibi3DRenderer";
import { MascotEyesOverlay } from "./mascot/MascotEyesOverlay";
import type { MascotEyeStyle, MascotExpression, MascotType } from "../types";

interface PixaMascotProps {
  mascotType?: MascotType;
  color: string;
  eyeStyle: MascotEyeStyle;
  theme?: "light" | "dark";
  size?: number;
  state?: "idle" | "listening" | "thinking" | "happy" | "sleeping";
  rmsLevel?: number;
  forcedExpression?: MascotExpression | null;
  interactive?: boolean;
  onClick?: () => void;
  className?: string;
}

const FLAME_PATH =
  "M50 11 " +
  "C56 11, 59 18, 60 27 " +
  "C62 24, 67 21, 71 25 " +
  "C76 30, 82 44, 83 58 " +
  "C84 75, 72 86, 50 86 " +
  "C28 86, 17 75, 18 58 " +
  "C19 46, 23 35, 29 29 " +
  "C32 26, 36 28, 37 33 " +
  "C39 21, 44 11, 50 11 Z";

// Notched-ear Neko Cat silhouette inspired by user reference image 1
const CAT_PATH =
  "M24 20 " +
  "C25 14, 30 14, 34 21 " +
  "L44 34 " +
  "C47 33, 53 33, 56 34 " +
  "L72 22 " +
  "C78 18, 83 22, 81 30 " +
  "L77 45 " +
  "C82 52, 84 62, 80 71 " +
  "C75 82, 63 85, 50 85 " +
  "C36 85, 24 81, 20 71 " +
  "C16 61, 18 50, 23 42 " +
  "L20 35 L25 32 L19 29 L24 26 Z";

// Cute curved flame ahoge tuft on top of Chibi
const CHIBI_AHOGE_PATH =
  "M46 18 C43 12, 47 7, 51 10 C50 6, 55 4, 57 9 C60 13, 57 18, 52 19 Z";

// Chibi dome (upper hair silhouette)
const CHIBI_DOME_PATH =
  "M17 56 C17 30, 32 16, 50 16 C68 16, 83 30, 83 56 C83 62, 79 65, 73 64 L27 64 C21 65, 17 62, 17 56 Z";

/**
 * Plush 3D-shaded Pixa Mascot supporting 3 silhouettes:
 * - "api" (3-peak flame blob)
 * - "kucing" (notched-ear cat with whisker pills)
 * - "chibi" (soft-3D vinyl chibi girl matching reference with scalloped curls, ears, AO shadows & calibrated small eyes)
 */
export function PixaMascot({
  mascotType = "api",
  color,
  eyeStyle,
  theme = "light",
  size = 84,
  state = "idle",
  rmsLevel = 0,
  forcedExpression = null,
  interactive = true,
  onClick,
  className = "",
}: PixaMascotProps) {
  const uid = useId().replace(/:/g, "");
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const svgRef = useRef<SVGSVGElement | null>(null);

  const [eyeOffset, setEyeOffset] = useState({ x: 0, y: 0 });
  const [isBlinking, setIsBlinking] = useState(false);
  const [isSquinting, setIsSquinting] = useState(false);
  const [isBooping, setIsBooping] = useState(false);
  const [isSurprised, setIsSurprised] = useState(false);

  const palette = useMemo(() => deriveMascotPalette(color, theme), [color, theme]);

  const activeSleeping = state === "sleeping" || forcedExpression === "tidur";
  const activeListening = state === "listening" || forcedExpression === "dengar";
  const activeThinking = state === "thinking" || forcedExpression === "melirik";
  const activeSurprised = isSurprised || forcedExpression === "kaget";
  const activeHappy =
    !activeSleeping && !activeSurprised && (state === "happy" || isSquinting || forcedExpression === "sipit");

  useEffect(() => {
    const handleMove = (e: MouseEvent) => {
      if (activeSleeping || forcedExpression === "melirik" || state === "thinking") return;
      const el = svgRef.current || wrapRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const dx = e.clientX - cx;
      const dy = e.clientY - cy;
      const dist = Math.hypot(dx, dy) || 1;
      const maxX = mascotType === "chibi" ? 3.2 : 4.2;
      const maxY = mascotType === "chibi" ? 2.2 : 2.8;
      const factor = Math.min(1, dist / 220);
      setEyeOffset({
        x: (dx / dist) * maxX * factor,
        y: (dy / dist) * maxY * factor,
      });
    };

    window.addEventListener("mousemove", handleMove, { passive: true });
    return () => window.removeEventListener("mousemove", handleMove);
  }, [activeSleeping, forcedExpression, state, mascotType]);

  useEffect(() => {
    if (forcedExpression || state === "happy" || activeSleeping) return;
    let alive = true;
    let timer: number;

    const scheduleBlink = () => {
      const delay = 2500 + Math.random() * 2600;
      timer = window.setTimeout(() => {
        if (!alive) return;
        setIsBlinking(true);
        window.setTimeout(() => {
          if (!alive) return;
          setIsBlinking(false);
          scheduleBlink();
        }, 140);
      }, delay);
    };

    scheduleBlink();
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [forcedExpression, state, activeSleeping]);

  useEffect(() => {
    if (!forcedExpression) return;
    if (forcedExpression === "kedip") {
      setIsBlinking(true);
      const t1 = window.setTimeout(() => setIsBlinking(false), 140);
      const t2 = window.setTimeout(() => setIsBlinking(true), 240);
      const t3 = window.setTimeout(() => setIsBlinking(false), 380);
      return () => {
        window.clearTimeout(t1);
        window.clearTimeout(t2);
        window.clearTimeout(t3);
      };
    }
    if (forcedExpression === "sipit") {
      setIsSquinting(true);
      const t = window.setTimeout(() => setIsSquinting(false), 1200);
      return () => window.clearTimeout(t);
    }
    if (forcedExpression === "kaget") {
      setIsSurprised(true);
      const t = window.setTimeout(() => setIsSurprised(false), 950);
      return () => window.clearTimeout(t);
    }
    if (forcedExpression === "melirik") {
      setEyeOffset({ x: -4.2, y: -0.3 });
      const t1 = window.setTimeout(() => setEyeOffset({ x: 4.2, y: -0.3 }), 420);
      const t2 = window.setTimeout(() => setEyeOffset({ x: 0, y: 0 }), 950);
      return () => {
        window.clearTimeout(t1);
        window.clearTimeout(t2);
      };
    }
    return undefined;
  }, [forcedExpression]);

  const handleClick = () => {
    if (!interactive) return;
    setIsBooping(true);
    setIsSquinting(true);
    window.setTimeout(() => setIsBooping(false), 380);
    window.setTimeout(() => setIsSquinting(false), 580);
    onClick?.();
  };

  const listenScale = activeListening
    ? 1 + Math.min(0.11, rmsLevel * 0.16)
    : activeSurprised
      ? 1.09
      : isBooping
        ? 1.07
        : 1;

  // Calibrated eye geometry per silhouette (Chibi uses smaller, sleeker eyes matching reference)
  const isChibi = mascotType === "chibi";
  const eyeCenterY = isChibi ? 63.5 : 61;
  const eyeSpreadX = mascotType === "kucing" ? 13.5 : isChibi ? 9.6 : 10.75;

  const kapsulW = isChibi ? 7.6 : 10.8;
  const kapsulH = isChibi ? 13.8 : 19.6;
  const bulatR = isChibi ? 5.6 : 8.4;
  const arcHalfW = isChibi ? 4.8 : 6.8;
  const arcDepth = isChibi ? 4.1 : 5.5;
  const arcStroke = isChibi ? 4.2 : 5.4;
  const sleepStroke = isChibi ? 3.8 : 4.8;

  const eyeScaleY = isBlinking
    ? 0.08
    : activeSurprised
      ? 1.24
      : activeListening
        ? 1.1
        : 1;

  const effectiveEyeStyle: MascotEyeStyle = activeHappy ? "sipit" : eyeStyle;

  return (
    <div
      ref={wrapRef}
      className={`pixa-mascot-wrap ${activeListening ? "is-listening" : ""} ${activeThinking ? "is-thinking" : ""} ${activeSleeping ? "is-sleeping" : ""} ${activeSurprised ? "is-surprised" : ""} ${isBooping ? "is-booping" : ""} ${className}`}
      style={{ width: size, height: size }}
      onClick={handleClick}
      role={interactive ? "button" : undefined}
      tabIndex={interactive ? 0 : undefined}
      aria-label="Maskot Pixa"
      onKeyDown={(e) => {
        if (interactive && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          handleClick();
        }
      }}
    >
      {activeListening && (
        <>
          <span className="mascot-ripple mascot-ripple-1" style={{ borderColor: palette.mid }} />
          <span className="mascot-ripple mascot-ripple-2" style={{ borderColor: palette.highlight }} />
        </>
      )}

      {activeSleeping && (
        <span className="mascot-zzz" aria-hidden="true">
          <span className="zzz-1">z</span>
          <span className="zzz-2">Z</span>
        </span>
      )}

      {mascotType === "chibi" ? (
        <div
          style={{
            position: "relative",
            width: size,
            height: size,
            transform: `scale(${listenScale})`,
            transition: "transform 130ms cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        >
          <Chibi3DRenderer
            color={color}
            size={size}
            glowColor={palette.glow}
            isListening={activeListening}
          />
          <MascotEyesOverlay
            eyeStyle={eyeStyle}
            eyeOffset={eyeOffset}
            eyeScaleY={eyeScaleY}
            activeSleeping={activeSleeping}
            activeThinking={activeThinking}
            activeHappy={activeHappy}
          />
        </div>
      ) : (
        <svg
        ref={svgRef}
        viewBox="0 0 100 100"
        width={size}
        height={size}
        style={{
          overflow: "visible",
          transform: `scale(${listenScale})`,
          transition: "transform 130ms cubic-bezier(0.22, 1, 0.36, 1)",
        }}
      >
        <defs>
          <radialGradient id={`body-${uid}`} cx="36%" cy="26%" r="76%" fx="32%" fy="22%">
            <stop offset="0%" stopColor={palette.highlight} />
            <stop offset="48%" stopColor={palette.mid} />
            <stop offset="100%" stopColor={palette.deep} />
          </radialGradient>

          <radialGradient id={`curl-${uid}`} cx="40%" cy="28%" r="72%">
            <stop offset="0%" stopColor={palette.highlight} />
            <stop offset="56%" stopColor={palette.mid} />
            <stop offset="100%" stopColor={palette.deep} />
          </radialGradient>

          <radialGradient id={`face-${uid}`} cx="50%" cy="56%" r="60%">
            <stop offset="0%" stopColor={palette.highlight} />
            <stop offset="52%" stopColor={palette.mid} />
            <stop offset="100%" stopColor={palette.deep} />
          </radialGradient>

          <radialGradient id={`ear-${uid}`} cx="38%" cy="32%" r="70%">
            <stop offset="0%" stopColor={palette.highlight} />
            <stop offset="60%" stopColor={palette.mid} />
            <stop offset="100%" stopColor={palette.deep} />
          </radialGradient>

          <radialGradient id={`bounce-${uid}`} cx="50%" cy="94%" r="54%">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.34" />
            <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
          </radialGradient>

          <linearGradient id={`sheen-${uid}`} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.72" />
            <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.0" />
          </linearGradient>

          <linearGradient id={`chin-rim-${uid}`} x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0" />
            <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0.38" />
          </linearGradient>

          <clipPath id={`clip-flame-${uid}`}>
            <path d={FLAME_PATH} />
          </clipPath>

          <clipPath id={`clip-cat-${uid}`}>
            <path d={CAT_PATH} />
          </clipPath>

          <clipPath id={`clip-face-${uid}`}>
            <ellipse cx="50" cy="61.5" rx="23.5" ry="20.5" />
          </clipPath>

          <filter id={`soft-${uid}`} x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="3.4" />
          </filter>

          <filter id={`ao-${uid}`} x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="2.1" />
          </filter>

          <radialGradient id={`shadow-${uid}`} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={palette.deep} stopOpacity="0.36" />
            <stop offset="100%" stopColor={palette.deep} stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* Ground ambient float shadow */}
        <ellipse cx="50" cy="91.5" rx="28" ry="5.2" fill={`url(#shadow-${uid})`} />

        {/* === SILHOUETTE 1: API (Plush 3-peak Flame) === */}
        {mascotType === "api" && (
          <>
            <path
              d={FLAME_PATH}
              fill={palette.glow}
              filter={`url(#soft-${uid})`}
              opacity={activeListening ? 0.92 : 0.48}
              transform="translate(0, 2)"
            />
            <path d={FLAME_PATH} fill={`url(#body-${uid})`} />
            <g clipPath={`url(#clip-flame-${uid})`}>
              <ellipse cx="50" cy="88" rx="34" ry="18" fill={`url(#bounce-${uid})`} />
              <path
                d="M27 56 C26 45, 31 35, 36 31"
                fill="none"
                stroke={`url(#sheen-${uid})`}
                strokeWidth="5.2"
                strokeLinecap="round"
                opacity="0.72"
              />
              <path
                d="M42 29 C44 21, 47 16, 51 15"
                fill="none"
                stroke="#FFFFFF"
                strokeWidth="3.6"
                strokeLinecap="round"
                opacity="0.58"
              />
              <path d={FLAME_PATH} fill="none" stroke={palette.deep} strokeWidth="3.5" opacity="0.22" />
            </g>
          </>
        )}

        {/* === SILHOUETTE 2: KUCING (Neko Cat with notched ear & whisker pills) === */}
        {mascotType === "kucing" && (
          <>
            <path
              d={CAT_PATH}
              fill={palette.glow}
              filter={`url(#soft-${uid})`}
              opacity={activeListening ? 0.92 : 0.48}
              transform="translate(0, 2)"
            />
            <rect x="6" y="61" width="9" height="4.2" rx="2.1" fill={`url(#body-${uid})`} transform="rotate(-12 10.5 63.1)" />
            <rect x="5" y="70" width="12" height="4.4" rx="2.2" fill={`url(#body-${uid})`} transform="rotate(-24 11 72.2)" />
            <rect x="85" y="61" width="9" height="4.2" rx="2.1" fill={`url(#body-${uid})`} transform="rotate(12 89.5 63.1)" />
            <rect x="83" y="70" width="12" height="4.4" rx="2.2" fill={`url(#body-${uid})`} transform="rotate(24 89 72.2)" />

            <path d={CAT_PATH} fill={`url(#body-${uid})`} />
            <g clipPath={`url(#clip-cat-${uid})`}>
              <ellipse cx="50" cy="87" rx="34" ry="16" fill={`url(#bounce-${uid})`} />
              <path
                d="M27 36 C30 28, 34 25, 39 29"
                fill="none"
                stroke={`url(#sheen-${uid})`}
                strokeWidth="4.4"
                strokeLinecap="round"
                opacity="0.65"
              />
              <path
                d="M22 57 C22 49, 25 43, 29 40"
                fill="none"
                stroke="#FFFFFF"
                strokeWidth="3.5"
                strokeLinecap="round"
                opacity="0.5"
              />
              <path d={CAT_PATH} fill="none" stroke={palette.deep} strokeWidth="3.2" opacity="0.2" />
            </g>
          </>
        )}

        {/* === SHARED PURE-WHITE EXPRESSIVE EYES === */}
        <g
          className={`mascot-eyes ${activeThinking ? "eyes-thinking" : ""}`}
          style={{
            transform: `translate(${eyeOffset.x}px, ${eyeOffset.y}px) scaleY(${eyeScaleY})`,
            transformOrigin: `50px ${eyeCenterY}px`,
            transition: "transform 130ms cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        >
          {activeSleeping ? (
            <>
              <path
                d={`M${50 - eyeSpreadX - arcHalfW} ${eyeCenterY - 0.8} Q${50 - eyeSpreadX} ${eyeCenterY + arcDepth} ${50 - eyeSpreadX + arcHalfW} ${eyeCenterY - 0.8}`}
                fill="none"
                stroke="#FFFFFF"
                strokeWidth={sleepStroke}
                strokeLinecap="round"
              />
              <path
                d={`M${50 + eyeSpreadX - arcHalfW} ${eyeCenterY - 0.8} Q${50 + eyeSpreadX} ${eyeCenterY + arcDepth} ${50 + eyeSpreadX + arcHalfW} ${eyeCenterY - 0.8}`}
                fill="none"
                stroke="#FFFFFF"
                strokeWidth={sleepStroke}
                strokeLinecap="round"
              />
            </>
          ) : effectiveEyeStyle === "kapsul" ? (
            <>
              <rect
                x={50 - eyeSpreadX - kapsulW / 2}
                y={eyeCenterY - kapsulH / 2}
                width={kapsulW}
                height={kapsulH}
                rx={kapsulW / 2}
                fill="#FFFFFF"
              />
              <rect
                x={50 + eyeSpreadX - kapsulW / 2}
                y={eyeCenterY - kapsulH / 2}
                width={kapsulW}
                height={kapsulH}
                rx={kapsulW / 2}
                fill="#FFFFFF"
              />
            </>
          ) : effectiveEyeStyle === "bulat" ? (
            <>
              <circle cx={50 - eyeSpreadX} cy={eyeCenterY} r={bulatR} fill="#FFFFFF" />
              <circle cx={50 + eyeSpreadX} cy={eyeCenterY} r={bulatR} fill="#FFFFFF" />
            </>
          ) : (
            <>
              <path
                d={`M${50 - eyeSpreadX - arcHalfW} ${eyeCenterY + 2} Q${50 - eyeSpreadX} ${eyeCenterY - arcDepth} ${50 - eyeSpreadX + arcHalfW} ${eyeCenterY + 2}`}
                fill="none"
                stroke="#FFFFFF"
                strokeWidth={arcStroke}
                strokeLinecap="round"
              />
              <path
                d={`M${50 + eyeSpreadX - arcHalfW} ${eyeCenterY + 2} Q${50 + eyeSpreadX} ${eyeCenterY - arcDepth} ${50 + eyeSpreadX + arcHalfW} ${eyeCenterY + 2}`}
                fill="none"
                stroke="#FFFFFF"
                strokeWidth={arcStroke}
                strokeLinecap="round"
              />
            </>
          )}
        </g>
      </svg>
      )}
    </div>
  );
}
