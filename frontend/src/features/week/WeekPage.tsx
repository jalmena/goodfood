import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchWeek,
  findPlates,
  forgetMeal,
  takeBack,
  tellAte,
  tellVerdict,
  type Found,
  type Gauge,
  type Liking,
  type Meal,
} from "../../lib/api";
import { Egg, YOLK } from "../../design-system/components/Egg";
import { Said, type Saying } from "../../design-system/components/Said";
import { dayName, es } from "../../lib/strings";

const w = es.week;
const LIKINGS: Liking[] = ["again", "fine", "no"];
/** How many days back a meal can be written down from this screen. */
const DAYS_BACK = [0, 1, 2];
/** The most plates offered for what is being typed. The best matches come first, and a phone has a keyboard up. */
const MOST_MATCHES = 5;

/**
 * One thing the week reads: a row of eggs, one for each thing counted, the sentence that says it, and where
 * its yardstick comes from. An egg has its yolk when the meal got there or the serving is there, and is an
 * empty ring otherwise: two states, so the row reads at a glance. A ceiling, such as meat, has no row.
 */
function Reading({ gauge }: { gauge: Gauge }) {
  return (
    <section className="reading">
      <h2>{gauge.title}</h2>
      {gauge.marks.length > 0 && (
        <div className="eggs" aria-hidden="true">
          {gauge.marks.map((mark, index) => (
            <span key={index} className={mark >= 1 ? undefined : "is-wanted"}>
              <Egg have={mark >= 1 ? YOLK.some : 0} size={26} />
            </span>
          ))}
        </div>
      )}
      <p className="reading-says">{gauge.says}.</p>
      <p className="reading-basis">
        {w.standing[gauge.standing]} {gauge.basis}
      </p>
    </section>
  );
}

/**
 * A meal the week knows of, and the way to take it back: one written down by hand is forgotten, and a dish
 * that was cooked goes back to not having been, with the pantry getting its food again.
 */
function Eaten({
  meal,
  today,
  open,
  onToggle,
  onTakeBack,
  onSay,
}: {
  meal: Meal;
  today: string;
  open: boolean;
  onToggle: () => void;
  onTakeBack: () => void;
  onSay: (liking: Liking) => void;
}) {
  return (
    <li className={meal.known ? "shelf" : "shelf is-wanted"}>
      <div className="shelf-row">
        <Egg have={meal.known ? YOLK.some : 0} size={30} />
        <button type="button" className="shelf-name" aria-expanded={open} onClick={onToggle}>
          {meal.name}
        </button>
        <span className="shelf-days">{dayName(meal.day, today)}</span>
        {meal.outside && <span className="shelf-note">{meal.known ? w.outside : w.unknown}</span>}
      </div>
      {open && (
        <div className="editor" role="group" aria-label={w.about(meal.name)}>
          {/* What was said of a dish that was cooked shows here, where it can be said again at any time. */}
          {!meal.outside && meal.group_id && (
            <div className="editor-ask" role="group" aria-label={w.howWasIt}>
              <p className="editor-note">{w.howWasIt}</p>
              {LIKINGS.map((one) => (
                <button
                  key={one}
                  type="button"
                  className="choice"
                  aria-pressed={meal.liking === one}
                  onClick={() => onSay(one)}
                >
                  {es.moment.likings[one]}
                </button>
              ))}
            </div>
          )}
          <button type="button" className="choice" onClick={onTakeBack}>
            {meal.outside ? w.notEaten : w.notCooked}
          </button>
          {!meal.outside && <p className="editor-note">{w.notCookedNote}</p>}
        </div>
      )}
    </li>
  );
}

/**
 * The week's compass: what the last seven days of eating add up to, and a way to write down a meal eaten out.
 * Nobody has to act on what it shows. The server weighs the menu and the shopping list by the same reading.
 */
export function WeekPage() {
  const client = useQueryClient();
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["week"], queryFn: fetchWeek });
  const [text, setText] = useState("");
  const [daysAgo, setDaysAgo] = useState(0);
  const [open, setOpen] = useState<string>();
  const [saying, setSaying] = useState<Saying>();
  const [failed, setFailed] = useState(false);
  const wanted = text.trim();
  const typing = wanted.length >= 2;
  const found = useQuery({ queryKey: ["plates", wanted], queryFn: () => findPlates(wanted), enabled: typing });

  // A dish taken back gives its food to the pantry again, so everything worked out from the pantry is stale.
  const refresh = (pantryToo = false) => client.invalidateQueries(pantryToo ? undefined : { queryKey: ["week"] });

  async function eat(said: { plate?: string; dish?: string; vegetarian?: boolean; text?: string }, name: string) {
    setFailed(false);
    try {
      const written = await tellAte({ ...said, days_ago: daysAgo });
      setSaying({ text: w.written(name, daysAgo), groupId: written.id });
      setText("");
      await refresh();
    } catch {
      setFailed(true);
    }
  }

  async function takeMealBack(meal: Meal) {
    setFailed(false);
    try {
      if (meal.id) await forgetMeal(meal.id);
      else if (meal.group_id) await takeBack(meal.group_id);
      setSaying({ text: es.said.undone });
      setOpen(undefined);
      await refresh(!meal.outside);
    } catch {
      setFailed(true);
    }
  }

  /** Say, or say again, how a dish that was cooked turned out. The menu follows it. */
  async function sayHowItWas(meal: Meal, liking: Liking) {
    if (!meal.group_id) return;
    setFailed(false);
    try {
      await tellVerdict(meal.group_id, { liking });
      setSaying({ text: es.moment.said[liking] });
      await Promise.all(["week", "menu", "dish", "shopping"].map((key) => client.invalidateQueries({ queryKey: [key] })));
    } catch {
      setFailed(true);
    }
  }

  async function undoWritten(id: string) {
    setFailed(false);
    try {
      await forgetMeal(id);
      setSaying({ text: es.said.undone });
      await refresh();
    } catch {
      setFailed(true);
    }
  }

  const pick = (one: Found) =>
    eat(one.kind === "plate" ? { plate: one.id } : { dish: one.id, vegetarian: one.vegetarian }, one.name);

  function submit(event: FormEvent) {
    event.preventDefault();
    if (wanted.length > 0) void eat({ text: wanted }, wanted);
  }

  if (!data) {
    return (
      <main className="page" aria-busy={isPending}>
        <h1>{w.title}</h1>
        {isError ? (
          <div className="state">
            <p role="alert">{w.error}</p>
            <button type="button" className="button" onClick={() => void refetch()}>
              {es.common.retry}
            </button>
          </div>
        ) : (
          <>
            <p className="visually-hidden" role="status">
              {w.loading}
            </p>
            <div className="bones" aria-hidden="true">
              <div className="bone" />
              <div className="bone" />
              <div className="bone" />
            </div>
          </>
        )}
      </main>
    );
  }

  return (
    <main className="page">
      <h1>{w.title}</h1>
      <p className="lead">{data.says}</p>

      <form className="add" onSubmit={submit}>
        <label htmlFor="ate">{w.log}</label>
        <input
          id="ate"
          type="search"
          value={text}
          placeholder={w.logHint}
          autoComplete="off"
          enterKeyHint="done"
          maxLength={80}
          onChange={(event) => setText(event.target.value)}
        />
      </form>
      {typing ? (
        <>
          <div className="offers" role="group" aria-label={w.when}>
            {DAYS_BACK.map((days) => (
              <button key={days} type="button" className="choice" aria-pressed={daysAgo === days} onClick={() => setDaysAgo(days)}>
                {w.daysAgo[days]}
              </button>
            ))}
          </div>
          {/* The days are a choice that stays; the plates are rows, each of which writes the meal down. */}
          <ul className="shelves is-plain" aria-label={w.which}>
            {found.data?.slice(0, MOST_MATCHES).map((one) => (
              <li key={`${one.kind}-${one.id}-${one.vegetarian}`} className="shelf">
                <div className="shelf-row">
                  <button type="button" className="shelf-name is-undated" onClick={() => void pick(one)}>
                    {one.name}
                  </button>
                </div>
              </li>
            ))}
            <li className="shelf">
              <div className="shelf-row">
                <button type="button" className="shelf-name is-undated" onClick={() => void eat({ text: wanted }, wanted)}>
                  {wanted}
                </button>
                <span className="shelf-note">{w.onlyName}</span>
              </div>
            </li>
          </ul>
        </>
      ) : (
        <p className="reading-basis">{w.logNote}</p>
      )}
      {failed && (
        <p className="alert" role="alert">
          {w.failed}
        </p>
      )}

      {data.meals.length > 0 && data.gauges.map((gauge) => <Reading key={gauge.key} gauge={gauge} />)}
      {data.meals.length > 0 && (
        <p className="note">
          {w.steers} {w.goal(es.diners.goals[data.goal] ?? "")}{" "}
          <Link className="text-link" to={`/settings/diners/${data.owner_id}`}>
            {w.changeGoal}
          </Link>
        </p>
      )}

      {data.meals.length > 0 && (
        <section>
          <h2>{w.seen}</h2>
          <p className="lead">{w.seenLead}</p>
          <ul className="shelves">
            {data.meals.map((meal) => {
              const key = meal.id ?? meal.group_id ?? meal.name;
              return (
                <Eaten
                  key={key}
                  meal={meal}
                  today={data.day}
                  open={open === key}
                  onToggle={() => setOpen(open === key ? undefined : key)}
                  onTakeBack={() => void takeMealBack(meal)}
                  onSay={(liking) => void sayHowItWas(meal, liking)}
                />
              );
            })}
          </ul>
        </section>
      )}
      <Said saying={saying} onUndo={(id) => void undoWritten(id)} />
    </main>
  );
}
