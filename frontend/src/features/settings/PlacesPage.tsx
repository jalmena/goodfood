import { useState } from "react";
import { Link } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Said, type Saying } from "../../design-system/components/Said";
import { fetchFoods, keepFood, type Food, type Place } from "../../lib/api";
import { capital, es, fold } from "../../lib/strings";

const s = es.settings;
const p = es.pantry;
const PLACES: Place[] = ["fridge", "freezer", "pantry"];

/** One food and where it is kept. Its name opens the three places it can go to. */
function Kept({
  food,
  open,
  onToggle,
  onMove,
}: {
  food: Food;
  open: boolean;
  onToggle: () => void;
  onMove: (place: Place) => void;
}) {
  return (
    <li className="shelf">
      <div className="shelf-row">
        <button type="button" className="shelf-name is-undated" aria-expanded={open} onClick={onToggle}>
          {capital(food.name)}
        </button>
        {food.usual && <span className="shelf-note">{s.usually(p.inPlace[food.usual])}</span>}
      </div>
      {open && (
        <div className="editor" role="group" aria-label={s.whereIs(food.name)}>
          {PLACES.map((place) => (
            <button
              key={place}
              type="button"
              className="choice"
              aria-pressed={food.place === place}
              onClick={() => onMove(place)}
            >
              {p.places[place]}
            </button>
          ))}
        </div>
      )}
    </li>
  );
}

/** Where this household keeps each food: the fridge, the freezer or the cupboards, one food at a time. */
export function PlacesPage() {
  const client = useQueryClient();
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["foods"], queryFn: () => fetchFoods() });
  const [open, setOpen] = useState<string>();
  const [text, setText] = useState("");
  const [saying, setSaying] = useState<Saying>();
  const [failed, setFailed] = useState(false);

  async function move(food: Food, place: Place) {
    setFailed(false);
    try {
      await keepFood(food.id, place);
      // The row leaves for another part of a long list: without a word, it would only seem to vanish.
      setSaying({ text: s.moved(capital(food.name), p.to[place]) });
      setOpen(undefined);
      // Where a food is kept changes its zone in the walk, its shelf life in the pantry and so the menu.
      await Promise.all(["foods", "pantry", "menu", "dish"].map((key) => client.invalidateQueries({ queryKey: [key] })));
    } catch {
      setFailed(true);
    }
  }

  if (!data) {
    return (
      <main className="page" aria-busy={isPending}>
        <Link className="back" to="/settings">
          {s.back}
        </Link>
        <h1>{s.places}</h1>
        {isError ? (
          <div className="state">
            <p role="alert">{s.placesError}</p>
            <button type="button" className="button" onClick={() => void refetch()}>
              {es.common.retry}
            </button>
          </div>
        ) : (
          <>
            <p className="visually-hidden" role="status">
              {s.placesLoading}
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

  const wanted = fold(text);
  const foods = data.filter((food) => !food.staple && (!wanted || fold(food.name).includes(wanted)));

  return (
    <main className="page">
      <Link className="back" to="/settings">
        {s.back}
      </Link>
      <h1>{s.places}</h1>
      <p className="lead">{s.placesLead}</p>

      <div className="add">
        <label htmlFor="find">{s.find}</label>
        <input
          id="find"
          type="search"
          value={text}
          placeholder={s.findHint}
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
          {s.failed}
        </p>
      )}
      {foods.length === 0 && <p className="note">{s.nothing}</p>}

      {PLACES.map((place) => {
        const here = foods.filter((food) => food.place === place);
        if (here.length === 0) return null;
        return (
          <section key={place}>
            <h2>{p.places[place]}</h2>
            <ul className="shelves is-plain">
              {here.map((food) => (
                <Kept
                  key={food.id}
                  food={food}
                  open={open === food.id}
                  onToggle={() => setOpen(open === food.id ? undefined : food.id)}
                  onMove={(to) => void move(food, to)}
                />
              ))}
            </ul>
          </section>
        );
      })}
      <Said saying={saying} onUndo={() => undefined} />
    </main>
  );
}
