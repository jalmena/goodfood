import { useState } from "react";
import { Link } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchFoods,
  fetchPantry,
  takeBack,
  tellBought,
  tellMoved,
  tellSeen,
  type Change,
  type Food,
  type Item,
  type Level,
  type Place,
} from "../../lib/api";
import { Egg, YOLK } from "../../design-system/components/Egg";
import { Said, type Saying } from "../../design-system/components/Said";
import { capital, es } from "../../lib/strings";

const p = es.pantry;
const PLACES: Place[] = ["fridge", "freezer", "pantry"];
/** Past this many days nobody plans around a date, so it is not shown. */
const WORTH_SHOWING = 30;

/** A food goodfood knows nothing about yet, as the row that lets somebody say it is there. */
function unknown(food: Food): Item {
  return {
    food,
    belief: { amount: 0, level: "none", place: food.place, days_left: null, lapsed: null },
    sureness: "sure",
    hurry: false,
  };
}

function Shelf({
  item,
  open,
  onToggle,
  onTell,
}: {
  item: Item;
  open: boolean;
  onToggle: () => void;
  onTell: (action: () => Promise<Change>, text: string) => void;
}) {
  const { food, belief } = item;
  const name = capital(food.name);
  const there = belief.amount > 0;
  const days = there && belief.days_left !== null && belief.days_left <= WORTH_SHOWING ? p.days(belief.days_left) : "";
  const doubt = item.sureness === "likely" ? p.likely : item.sureness === "doubtful" ? p.doubtful : "";
  // What the row says under the name. The yolk already shows how much there is, so the words keep to what is
  // worth a second look; a plain "there is some" is said only to those who cannot see the yolk.
  const plain = there && belief.level === "some" && !doubt;
  const note = !there && belief.lapsed ? p.lapsed : `${p.levels[belief.level]}. ${there ? doubt : ""}`.trim();
  const levels: Level[] = food.staple ? ["none", "plenty"] : ["none", "low", "some", "plenty"];
  const frozen = belief.place === "freezer";

  return (
    <li className="shelf">
      {/* A row of the menu: its name is the control and the whole row is its target. */}
      <div className="shelf-row">
        <Egg have={YOLK[belief.level]} size={30} />
        <button
          type="button"
          className={days ? "shelf-name" : "shelf-name is-undated"}
          aria-expanded={open}
          onClick={onToggle}
        >
          {name}
        </button>
        <span className={item.hurry ? "shelf-days is-hurry" : "shelf-days"}>{days}</span>
        <span className={plain ? "visually-hidden" : "shelf-note"}>{note}</span>
      </div>
      {open && (
        <div className="editor" role="group" aria-label={p.howMuch(food.name)}>
          {levels.map((level) => (
            <button
              key={level}
              type="button"
              className="choice"
              aria-pressed={belief.level === level}
              onClick={() => onTell(() => tellSeen(food.id, level), es.said.seen(name, p.levels[level]))}
            >
              {p.levels[level]}
            </button>
          ))}
          {!food.staple && (
            <button type="button" className="choice" onClick={() => onTell(() => tellBought(food.id), es.said.bought(name))}>
              {p.bought}
            </button>
          )}
          {there && !frozen && food.freezes !== null && (
            <button
              type="button"
              className="choice"
              onClick={() => onTell(() => tellMoved(food.id, "freezer"), es.said.moved(name, p.toFreezer))}
            >
              {p.toFreezer}
            </button>
          )}
          {there && frozen && food.place !== "freezer" && (
            <button
              type="button"
              className="choice"
              onClick={() => onTell(() => tellMoved(food.id, "fridge"), es.said.moved(name, p.toFridge))}
            >
              {p.toFridge}
            </button>
          )}
        </div>
      )}
    </li>
  );
}

export function PantryPage() {
  const client = useQueryClient();
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["pantry"], queryFn: fetchPantry });
  const [open, setOpen] = useState<string>();
  const [text, setText] = useState("");
  const [saying, setSaying] = useState<Saying>();
  const [failed, setFailed] = useState(false);
  const wanted = text.trim();
  const found = useQuery({
    queryKey: ["foods", wanted],
    queryFn: () => fetchFoods(wanted),
    enabled: wanted.length >= 2,
  });

  /** What changes when the pantry does: the pantry, the menu built on it and any dish that shows what is at home. */
  const refresh = () => Promise.all(["pantry", "menu", "dish"].map((key) => client.invalidateQueries({ queryKey: [key] })));

  async function tell(action: () => Promise<Change>, said: string) {
    setFailed(false);
    try {
      const change = await action();
      setSaying({ text: said, groupId: change.group_id });
      setOpen(undefined);
      setText("");
      await refresh();
    } catch {
      setFailed(true);
    }
  }

  async function undo(groupId: string) {
    setFailed(false);
    try {
      await takeBack(groupId);
      setSaying({ text: es.said.undone });
      await refresh();
    } catch {
      setFailed(true);
    }
  }

  if (!data) {
    return (
      <main className="page" aria-busy={isPending}>
        <h1>{p.title}</h1>
        {isError ? (
          <div className="state">
            <p role="alert">{p.error}</p>
            <button type="button" className="button" onClick={() => void refetch()}>
              {es.common.retry}
            </button>
          </div>
        ) : (
          <>
            <p className="visually-hidden" role="status">
              {p.loading}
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

  const known = new Map(data.map((item) => [item.food.id, item]));
  const counted = data.filter((item) => !item.food.staple);
  const basics = data.filter((item) => item.food.staple);
  const shelf = (item: Item) => (
    <Shelf
      key={item.food.id}
      item={item}
      open={open === item.food.id}
      onToggle={() => setOpen(open === item.food.id ? undefined : item.food.id)}
      onTell={(action, said) => void tell(action, said)}
    />
  );

  return (
    <main className="page">
      <h1>{p.title}</h1>
      <p className="lead">{counted.length ? p.lead : p.empty}</p>
      {counted.length === 0 && (
        <p className="actions">
          <Link className="button" to="/pantry/review">
            {p.review}
          </Link>
        </p>
      )}

      <div className="add">
        <label htmlFor="add">{p.add}</label>
        <input
          id="add"
          type="search"
          value={text}
          placeholder={p.addHint}
          autoComplete="off"
          enterKeyHint="search"
          onChange={(event) => {
            setText(event.target.value);
            setOpen(undefined);
          }}
        />
      </div>
      {failed && (
        <p className="alert" role="alert">
          {p.failed}
        </p>
      )}

      {wanted.length >= 2 ? (
        <section aria-live="polite">
          {found.data?.length === 0 && <p className="note">{p.nothingFound}</p>}
          <ul className="shelves">{found.data?.map((food) => shelf(known.get(food.id) ?? unknown(food)))}</ul>
        </section>
      ) : (
        <>
          {PLACES.map((place) => {
            const here = counted.filter((item) => item.belief.place === place);
            if (here.length === 0) return null;
            return (
              <section key={place}>
                <h2>{p.places[place]}</h2>
                <ul className="shelves">{here.map(shelf)}</ul>
              </section>
            );
          })}
          <section>
            <h2>{p.basics}</h2>
            <p className="note first">{p.basicsNote}</p>
            <ul className="shelves">{basics.map(shelf)}</ul>
          </section>
          {counted.length > 0 && (
            <p className="actions">
              <Link className="button is-quiet" to="/pantry/review">
                {p.reviewAgain}
              </Link>
              <Link className="button is-quiet" to="/settings/places">
                {es.settings.fromPantry}
              </Link>
            </p>
          )}
        </>
      )}
      <Said saying={saying} onUndo={(groupId) => void undo(groupId)} />
    </main>
  );
}
