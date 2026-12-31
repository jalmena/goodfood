import type { Level } from "../../lib/api";

/**
 * An egg seen from above, the one figure goodfood draws. Its yolk grows with how much there is: of a dish
 * already at home, or of a food on its shelf. Without a yolk there is none.
 */
export function Egg({ have, size }: { have: number; size: number }) {
  return (
    <svg className="egg" viewBox="0 0 40 40" width={size} height={size} aria-hidden="true" focusable="false">
      <circle className="egg-white" cx="20" cy="20" r="18" />
      {have > 0 && <circle className="egg-yolk" cx="20" cy="20" r={8 * have} />}
    </svg>
  );
}

/** How big the yolk is for each level a food can be at. */
export const YOLK: Record<Level, number> = { none: 0, low: 0.5, some: 0.85, plenty: 1.25 };
