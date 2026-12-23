interface ConcaveCornerProps {
  size?: number;
  fill?: string;
  rimStroke?: string;
  position:
    | "top-right"
    | "bottom-right"
    | "top-left"
    | "bottom-left"
    | "cutout-left"
    | "cutout-bottom";
  className?: string;
}

/**
 * Crisp SVG concave fillet curves with optional continuous Liquid Glass specular arc stroke.
 */
export function ConcaveCorner({
  size = 24,
  fill = "var(--bg-notch)",
  rimStroke,
  position,
  className = "",
}: ConcaveCornerProps) {
  let d = "";
  let arcD = "";
  switch (position) {
    case "top-right":
      d = `M ${size} 0 L ${size} ${size} L 0 ${size} A ${size} ${size} 0 0 0 ${size} 0 Z`;
      arcD = `M 0 ${size} A ${size} ${size} 0 0 0 ${size} 0`;
      break;
    case "bottom-right":
      d = `M 0 0 L ${size} 0 L ${size} ${size} A ${size} ${size} 0 0 0 0 0 Z`;
      arcD = `M 0 0 A ${size} ${size} 0 0 1 ${size} ${size}`;
      break;
    case "top-left":
      d = `M 0 0 L 0 ${size} L ${size} ${size} A ${size} ${size} 0 0 1 0 0 Z`;
      arcD = `M 0 0 A ${size} ${size} 0 0 0 ${size} ${size}`;
      break;
    case "bottom-left":
      d = `M 0 0 L ${size} 0 A ${size} ${size} 0 0 0 0 ${size} Z`;
      arcD = `M ${size} 0 A ${size} ${size} 0 0 0 0 ${size}`;
      break;
    case "cutout-left":
      d = `M 0 0 L ${size} 0 L ${size} ${size} A ${size} ${size} 0 0 0 0 0 Z`;
      break;
    case "cutout-bottom":
      d = `M 0 0 L ${size} 0 L ${size} ${size} A ${size} ${size} 0 0 0 0 0 Z`;
      break;
  }

  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      fill="none"
      className={className}
      aria-hidden="true"
      style={{ display: "block", pointerEvents: "none", overflow: "visible" }}
    >
      <path d={d} fill={fill} />
      {rimStroke && arcD && (
        <path d={arcD} stroke={rimStroke} strokeWidth="1.5" strokeLinecap="round" fill="none" />
      )}
    </svg>
  );
}
