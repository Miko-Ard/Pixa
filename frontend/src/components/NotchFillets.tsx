interface ConcaveCornerProps {
  size?: number;
  fill?: string;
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
 * Crisp SVG concave fillet curves used for:
 * - Outer right-edge or left-edge Windows side-notch
 * - Hero Card inverted corner cut-out for the Settings gear button
 */
export function ConcaveCorner({
  size = 24,
  fill = "var(--bg-notch)",
  position,
  className = "",
}: ConcaveCornerProps) {
  let d = "";
  switch (position) {
    case "top-right":
      d = `M ${size} 0 L ${size} ${size} L 0 ${size} A ${size} ${size} 0 0 0 ${size} 0 Z`;
      break;
    case "bottom-right":
      d = `M 0 0 L ${size} 0 L ${size} ${size} A ${size} ${size} 0 0 0 0 0 Z`;
      break;
    case "top-left":
      d = `M 0 0 L 0 ${size} L ${size} ${size} A ${size} ${size} 0 0 1 0 0 Z`;
      break;
    case "bottom-left":
      d = `M 0 0 L ${size} 0 A ${size} ${size} 0 0 0 0 ${size} Z`;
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
      style={{ display: "block", pointerEvents: "none" }}
    >
      <path d={d} fill={fill} />
    </svg>
  );
}
