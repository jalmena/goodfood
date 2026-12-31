import { useState } from "react";
import { Link } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  fetchDiners,
  fetchFoods,
  fetchKitchen,
  keepFood,
  tellKitchen,
  type Diner,
  type Food,
  type Kitchen,
  type Place,
} from "../../lib/api";
import { Said, type Saying } from "../../design-system/components/Said";
import { capital, es, fold } from "../../lib/strings";

const s = es.settings;
const p = es.pantry;
const PLACES: Place[] = ["fridge", "freezer", "pantry"];
/** The most portions a household may say it cooks at a time, and the days a trip may be for. The server holds the same lines. */
const MOST_PORTIONS = 8;
const HORIZON: [number, number] = [3, 10];

/** A number the household sets one step at a time. */
function Stepper({
  label,
  value,
  range: [least, most],
  fewer,
  more,
  onChange,
}: {
  label: string;
  value: number;
  range: [number, number];
  fewer: string;
  more: string;
  onChange: (value: number) => void;
}) {
  return (
    <div className="portions" role="group" aria-label={label}>
      <span>{label}</span>
      <button type="button" className="round" aria-label={fewer} disabled={value <= least} onClick={() => onChange(value - 1)}>
        −
      </button>
      <output aria-live="polite">{value}</output>
      <button type="button" className="round" aria-label={more} disabled={value >= most} onClick={() => onChange(value + 1)}>
        +
      </button>
    </div>
  );
}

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

/** A diner, as the settings list them: the name leads to the profile, and a line says what it holds. */
function Person({ diner }: { diner: Diner }) {
  const g = es.diners;
  const said = g.summary(g.diets[diner.diet] ?? "", g.appetites[String(diner.appetite)] ?? "", g.goals[diner.goal] ?? "");
  return (
    <li className="shelf">
      <div className="shelf-row">
        <Link className="shelf-name is-undated" to={`/settings/diners/${diner.id}`}>
          {diner.name}
        </Link>
        <span className="shelf-note">{said}</span>
      </div>
    </li>
  );
}

/** What is this household's own: who eats in it, how it cooks and shops, and where it keeps each food. */
export function SettingsPage() {
  const client = useQueryClient();
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["foods"], queryFn: () => fetchFoods() });
  const kitchen = useQuery({ queryKey: ["kitchen"], queryFn: fetchKitchen });
  const diners = useQuery({ queryKey: ["diners"], queryFn: fetchDiners });
  const [open, setOpen] = useState<string>();
  const [text, setText] = useState("");
  const [saying, setSaying] = useState<Saying>();
  const [failed, setFailed] = useState(false);

  async function say(said: Partial<Kitchen>, heard: string) {
    setFailed(false);
    try {
      client.setQueryData(["kitchen"], await tellKitchen(said));
      setSaying({ text: heard });
      // How the household cooks and shops changes what a dish opens at, what the menu weighs and what the list plans.
      await Promise.all(["menu", "dish", "shopping"].map((key) => client.invalidateQueries({ queryKey: [key] })));
    } catch {
      setFailed(true);
    }
  }

  async function move(food: Food, place: Place) {
    setFailed(false);
    try {
      await keepFood(food.id, place);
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
        <Link className="back" to="/">
          {es.dish.back}
        </Link>
        <h1>{s.title}</h1>
        {isError ? (
          <div className="state">
            <p role="alert">{s.error}</p>
            <button type="button" className="button" onClick={() => void refetch()}>
              {es.common.retry}
            </button>
          </div>
        ) : (
          <p className="visually-hidden" role="status">
            {s.loading}
          </p>
        )}
      </main>
    );
  }

  const wanted = fold(text);
  const foods = data.filter((food) => !food.staple && (!wanted || fold(food.name).includes(wanted)));

  return (
    <main className="page">
      <Link className="back" to="/">
        {es.dish.back}
      </Link>
      <h1>{s.title}</h1>
      {diners.data && (
        <section>
          <h2>{es.diners.title}</h2>
          <p className="lead">{es.diners.lead}</p>
          <ul className="shelves is-plain">
            {diners.data.map((diner) => (
              <Person key={diner.id} diner={diner} />
            ))}
          </ul>
          <p className="actions">
            <Link className="button is-quiet" to="/settings/diners/new">
              {es.diners.add}
            </Link>
          </p>
        </section>
      )}
      {kitchen.data && (
        <>
          <section>
            <h2>{s.portions}</h2>
            <p className="lead">{s.portionsLead}</p>
            <Stepper
              label={s.portions}
              value={kitchen.data.portions}
              range={[1, MOST_PORTIONS]}
              fewer={es.dish.fewer}
              more={es.dish.more}
              onChange={(portions) => void say({ portions }, s.portionsSaid(portions))}
            />
          </section>
          <section>
            <h2>{s.shopping}</h2>
            <p className="lead">{s.horizonLead}</p>
            <Stepper
              label={s.horizon}
              value={kitchen.data.horizon}
              range={HORIZON}
              fewer={s.fewerDays}
              more={s.moreDays}
              onChange={(horizon) => void say({ horizon }, s.horizonSaid(horizon))}
            />
          </section>
        </>
      )}
      <h2>{s.places}</h2>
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
