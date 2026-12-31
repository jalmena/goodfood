import { es } from "../../lib/strings";

/** What goodfood just wrote down, and the group of events to take back if it was a slip. */
export interface Saying {
  text: string;
  groupId?: string;
}

/** The line that confirms what was written down, with its way back. It stays until the next thing is said. */
export function Said({ saying, onUndo }: { saying?: Saying; onUndo: (groupId: string) => void }) {
  if (!saying) return null;
  const { groupId } = saying;
  return (
    <div className="said" role="status">
      <span>{saying.text}</span>
      {groupId && (
        <button type="button" className="quiet-button" onClick={() => onUndo(groupId)}>
          {es.said.undo}
        </button>
      )}
    </div>
  );
}
