import { useEffect, useState } from "react";
import { es } from "../../lib/strings";

/** What goodfood just wrote down, and the group of events to take back if it was a slip. */
export interface Saying {
  text: string;
  groupId?: string;
}

/** How long a line stays, in milliseconds: longer when it carries a way back. */
const STAYS = { plain: 4_000, withUndo: 10_000 };

/**
 * The line that confirms what was written down, with its way back. It leaves by itself after a few seconds,
 * so it does not sit on the row at the foot of the screen, and it waits while it is touched or holds the focus.
 */
export function Said({ saying, onUndo }: { saying?: Saying; onUndo: (groupId: string) => void }) {
  const [gone, setGone] = useState<Saying>();
  const [held, setHeld] = useState(false);

  useEffect(() => {
    if (!saying || held) return;
    const timer = window.setTimeout(() => setGone(saying), saying.groupId ? STAYS.withUndo : STAYS.plain);
    return () => window.clearTimeout(timer);
  }, [saying, held]);

  if (!saying || gone === saying) return null;
  const { groupId } = saying;
  return (
    <div
      className="said"
      role="status"
      onPointerEnter={() => setHeld(true)}
      onPointerLeave={() => setHeld(false)}
      onFocus={() => setHeld(true)}
      onBlur={() => setHeld(false)}
    >
      <span>{saying.text}</span>
      {groupId && (
        <button type="button" className="quiet-button" onClick={() => onUndo(groupId)}>
          {es.said.undo}
        </button>
      )}
    </div>
  );
}
