import type { MascotEyeStyle } from "../../types";

interface MascotEyesOverlayProps {
  eyeStyle: MascotEyeStyle;
  eyeOffset: { x: number; y: number };
  eyeScaleY: number;
  activeSleeping: boolean;
  activeThinking: boolean;
  activeHappy: boolean;
}

// Exact normalized coordinates measured from canonical 512x512 Chibi 3D base:
// left:  cx=0.3890, cy=0.6667, w=0.0666, h=0.1239
// right: cx=0.6079, cy=0.6666, w=0.0675, h=0.1239
const LEFT_X = 38.9;
const RIGHT_X = 60.8;
const EYE_Y = 66.66;

export function MascotEyesOverlay({
  eyeStyle,
  eyeOffset,
  eyeScaleY,
  activeSleeping,
  activeThinking,
  activeHappy,
}: MascotEyesOverlayProps) {
  const effectiveStyle: MascotEyeStyle = activeHappy ? "sipit" : eyeStyle;

  return (
    <svg
      viewBox="0 0 100 100"
      aria-hidden="true"
      style={{
        position: "absolute",
        inset: 0,
        width: "100%",
        height: "100%",
        pointerEvents: "none",
        overflow: "visible",
      }}
    >
      <g
        className={`mascot-eyes ${activeThinking ? "eyes-thinking" : ""}`}
        style={{
          transform: `translate(${eyeOffset.x}px, ${eyeOffset.y}px) scaleY(${eyeScaleY})`,
          transformOrigin: `50px ${EYE_Y}px`,
          transition: "transform 130ms cubic-bezier(0.22, 1, 0.36, 1)",
        }}
      >
        {activeSleeping ? (
          <>
            <path
              d={`M${LEFT_X - 4.4} ${EYE_Y - 0.6} Q${LEFT_X} ${EYE_Y + 3.8} ${LEFT_X + 4.4} ${EYE_Y - 0.6}`}
              fill="none"
              stroke="#FFFFFF"
              strokeWidth="3.6"
              strokeLinecap="round"
            />
            <path
              d={`M${RIGHT_X - 4.4} ${EYE_Y - 0.6} Q${RIGHT_X} ${EYE_Y + 3.8} ${RIGHT_X + 4.4} ${EYE_Y - 0.6}`}
              fill="none"
              stroke="#FFFFFF"
              strokeWidth="3.6"
              strokeLinecap="round"
            />
          </>
        ) : effectiveStyle === "kapsul" ? (
          <>
            <rect
              x={LEFT_X - 3.35}
              y={EYE_Y - 6.2}
              width="6.7"
              height="12.4"
              rx="3.35"
              fill="#FFFFFF"
            />
            <rect
              x={RIGHT_X - 3.35}
              y={EYE_Y - 6.2}
              width="6.7"
              height="12.4"
              rx="3.35"
              fill="#FFFFFF"
            />
          </>
        ) : effectiveStyle === "bulat" ? (
          <>
            <circle cx={LEFT_X} cy={EYE_Y} r="5.1" fill="#FFFFFF" />
            <circle cx={RIGHT_X} cy={EYE_Y} r="5.1" fill="#FFFFFF" />
          </>
        ) : (
          <>
            <path
              d={`M${LEFT_X - 4.6} ${EYE_Y + 1.8} Q${LEFT_X} ${EYE_Y - 3.8} ${LEFT_X + 4.6} ${EYE_Y + 1.8}`}
              fill="none"
              stroke="#FFFFFF"
              strokeWidth="3.9"
              strokeLinecap="round"
            />
            <path
              d={`M${RIGHT_X - 4.6} ${EYE_Y + 1.8} Q${RIGHT_X} ${EYE_Y - 3.8} ${RIGHT_X + 4.6} ${EYE_Y + 1.8}`}
              fill="none"
              stroke="#FFFFFF"
              strokeWidth="3.9"
              strokeLinecap="round"
            />
          </>
        )}
      </g>
    </svg>
  );
}
