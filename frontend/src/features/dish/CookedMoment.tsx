import { useEffect, useRef, useState } from "react";
import { takeBack, tellSeen, tellVerdict, type Liking, type Made, type Remark } from "../../lib/api";
import { capital, es } from "../../lib/strings";

const m = es.moment;
const LIKINGS: Liking[] = ["again", "fine", "no"];

/**
 * The moment a dish is cooked. It covers the screen: the dish's egg is cracked across it, its row of the menu
 * is printed under it and the minutes turn to say it is done. Then it asks what only the cook knows, a tap at
 * a time, and nothing it asks has to be answered: how it turned out, what to remember the next time, and
 * whether anything ran out. Each answer is kept as it is given.
 *
 * It is the one thing in goodfood that moves. A tap anywhere ends the movement at once, and a system that
 * asks for less motion never sees it.
 */
export function CookedMoment({
  name,
  minutes,
  made,
  onClose,
  onUndo,
}: {
  name: string;
  minutes: number;
  made: Made;
  onClose: () => void;
  onUndo: () => void;
}) {
  const sheet = useRef<HTMLDialogElement>(null);
  const row = useRef<HTMLHeadingElement>(null);
  const [skipped, setSkipped] = useState(false);
  const [liking, setLiking] = useState<Liking>();
  const [remarks, setRemarks] = useState<Remark[]>([]);
  // The foods said to have run out, each with the note to take back if it was a slip of the finger.
  const [gone, setGone] = useState<Record<string, string>>({});
  const [failed, setFailed] = useState(false);
  // Whether taking the cooking back is being asked about: one tap opens the question, a second answers it.
  const [undoing, setUndoing] = useState(false);

  useEffect(() => {
    const dialog = sheet.current;
    if (dialog && !dialog.open) dialog.showModal();
    // The moment opens on what it says, not on an answer: no pill is waiting under the finger.
    row.current?.focus();
  }, []);

  /** Keep one answer. The pill only stays pressed once the server has it. */
  async function keep(write: () => Promise<unknown>, show: () => void) {
    setFailed(false);
    try {
      await write();
      show();
    } catch {
      setFailed(true);
    }
  }

  const like = (said: Liking) => void keep(() => tellVerdict(made.group_id, { liking: said }), () => setLiking(said));

  function remark(one: Remark) {
    const next = remarks.includes(one) ? remarks.filter((other) => other !== one) : [...remarks, one];
    void keep(() => tellVerdict(made.group_id, { remarks: next }), () => setRemarks(next));
  }

  function ranOut(foodId: string) {
    const note = gone[foodId];
    if (note) {
      void keep(() => takeBack(note), () => setGone(({ [foodId]: _, ...rest }) => rest));
    } else {
      let written = "";
      void keep(
        async () => {
          written = (await tellSeen(foodId, "none")).group_id;
        },
        () => setGone((before) => ({ ...before, [foodId]: written })),
      );
    }
  }

  return (
    <dialog
      ref={sheet}
      className={skipped ? "moment is-skipped" : "moment"}
      data-said={liking}
      aria-labelledby="moment-row"
      // A tap anywhere ends the movement at once. It is a shortcut for a finger and nothing is lost without
      // it, so it is no button; what is still out of sight cannot be hit, because it is not there yet.
      onClick={() => setSkipped(true)}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div className="moment-stage">
        <svg className="fried" viewBox="0 0 200 200" width="164" height="164" aria-hidden="true" focusable="false">
          <g className="fried-ripple">
            <circle className="fried-white" cx="100" cy="100" r="94" />
          </g>
          <g className="fried-liking">
            <circle className="fried-yolk" cx="100" cy="100" r="40" />
          </g>
        </svg>
        <h1 id="moment-row" ref={row} tabIndex={-1} className="moment-row">
          <span className="moment-name">{name}</span>
          <span className="moment-time">
            <span className="moment-roll">
              <span aria-hidden="true">{es.menu.minutes(minutes)}</span>
              <span className="is-done">{m.done}</span>
            </span>
          </span>
        </h1>
        <span className="moment-rule" />
      </div>
      <p className={liking === "again" ? "moment-why is-liked" : "moment-why"} role="status">
        {liking ? m.said[liking] : m.noted}
      </p>

      <section className="moment-ask">
        <h2>{m.ask}</h2>
        <div className="offers" role="group" aria-label={m.ask}>
          {LIKINGS.map((one) => (
            <button key={one} type="button" className="choice" aria-pressed={liking === one} onClick={() => like(one)}>
              {m.likings[one]}
            </button>
          ))}
        </div>
      </section>

      {/* What is asked next waits for the first answer, so the screen never opens as a form. */}
      <div className="moment-more" hidden={!liking}>
        {made.remarks.length > 0 && (
          <section>
            <h2>{m.next}</h2>
            <div className="offers" role="group" aria-label={m.next}>
              {made.remarks.map((one) => (
                <button
                  key={one}
                  type="button"
                  className="choice"
                  aria-pressed={remarks.includes(one)}
                  onClick={() => remark(one)}
                >
                  {m.remarks[one]}
                </button>
              ))}
            </div>
          </section>
        )}
        {made.used.length > 0 && (
          <section>
            <h2>{m.gone}</h2>
            <div className="offers" role="group" aria-label={m.gone}>
              {made.used.map((food) => (
                <button
                  key={food.food_id}
                  type="button"
                  className="choice"
                  aria-pressed={food.food_id in gone}
                  onClick={() => ranOut(food.food_id)}
                >
                  {capital(food.name)}
                </button>
              ))}
            </div>
          </section>
        )}
      </div>

      {failed && (
        <p className="alert flush" role="alert">
          {m.failed}
        </p>
      )}
      {/* The way out stays in sight however many questions are open. Taking the cooking back gives the food
          to the pantry again and drops what was answered, so it asks first, in place. */}
      <div className="moment-close">
        {undoing ? (
          <>
            <p className="moment-undo">{m.undoAsk}</p>
            <p className="moment-ends">
              <button type="button" className="button" onClick={onUndo}>
                {m.undoYes}
              </button>
              <button type="button" className="button is-quiet" onClick={() => setUndoing(false)}>
                {m.undoNo}
              </button>
            </p>
          </>
        ) : (
          <p className="moment-ends">
            <button type="button" className="button" onClick={onClose}>
              {m.ready}
            </button>
            <button type="button" className="quiet-button is-muted" onClick={() => setUndoing(true)}>
              {m.undo}
            </button>
          </p>
        )}
      </div>
    </dialog>
  );
}
