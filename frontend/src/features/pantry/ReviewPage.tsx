import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchFoods, fetchPantry, tellReview, type Food, type Place } from "../../lib/api";
import { Egg, YOLK } from "../../design-system/components/Egg";
import { capital, es } from "../../lib/strings";

const r = es.review;
const PLACES: Place[] = ["fridge", "freezer", "pantry"];
const GROUPS = Object.keys(r.groups);
/** What a tap does to a food: nothing marked, then there is some, then there is little, then nothing again. */
type Mark = "none" | "some" | "low";
const NEXT: Record<Mark, Mark> = { none: "some", some: "low", low: "none" };

function Chip({ food, mark, onTap }: { food: Food; mark: Mark; onTap: () => void }) {
  return (
    <button type="button" className={`chip is-${mark}`} aria-pressed={mark !== "none"} onClick={onTap}>
      <Egg have={YOLK[mark]} size={20} />
      <span>
        {capital(food.name)}
        {mark === "low" && <span className="chip-little">, {r.little}</span>}
      </span>
      <span className="visually-hidden">, {r.state[mark]}</span>
    </button>
  );
}

/** The first walk through the kitchen: the usual foods, zone by zone, and a tap on what is there. */
export function ReviewPage() {
  const navigate = useNavigate();
  const client = useQueryClient();
  const { data, isPending, isError, refetch } = useQuery({
    queryKey: ["foods"],
    queryFn: () => fetchFoods(),
    staleTime: Infinity,
  });
  // What goodfood already believes is there comes marked, so a second walk only says what has changed.
  const pantry = useQuery({ queryKey: ["pantry"], queryFn: fetchPantry });
  const known = useMemo(() => {
    const there: Record<string, Mark> = {};
    for (const item of pantry.data ?? []) {
      if (item.belief.amount > 0 && !item.food.staple) there[item.food.id] = item.belief.level === "low" ? "low" : "some";
    }
    return there;
  }, [pantry.data]);
  const [step, setStep] = useState(0);
  const [marks, setMarks] = useState<Record<string, Mark>>({});
  const [saving, setSaving] = useState(false);
  const [failed, setFailed] = useState(false);

  const place = PLACES[step] ?? "pantry";
  const last = step === PLACES.length - 1;
  const here = (data ?? []).filter((food) => food.place === place && !food.staple);
  const markOf = (foodId: string): Mark => marks[foodId] ?? known[foodId] ?? "none";
  const marked = Object.entries(marks).filter(([foodId, mark]) => mark !== (known[foodId] ?? "none"));

  function move(to: number) {
    setStep(to);
    window.scrollTo({ top: 0 });
  }

  async function save() {
    setFailed(false);
    setSaving(true);
    try {
      await tellReview(marked.map(([food_id, level]) => ({ food_id, level })));
      await Promise.all(["pantry", "menu", "dish"].map((key) => client.invalidateQueries({ queryKey: [key] })));
      void navigate("/");
    } catch {
      setFailed(true);
      setSaving(false);
    }
  }

  if (!data || !pantry.data) {
    return (
      <main className="page" aria-busy={isPending || pantry.isPending}>
        <h1>{r.title}</h1>
        {isError || pantry.isError ? (
          <div className="state">
            <p role="alert">{es.pantry.error}</p>
            <button type="button" className="button" onClick={() => void Promise.all([refetch(), pantry.refetch()])}>
              {es.common.retry}
            </button>
          </div>
        ) : (
          <div className="bones" aria-hidden="true">
            <div className="bone" />
            <div className="bone" />
          </div>
        )}
      </main>
    );
  }

  return (
    <main className="page">
      <h1>{r.title}</h1>
      <p className="lead">{r.lead}</p>
      <p className="lead">
        {r.elsewhere}{" "}
        <Link className="text-link" to="/settings/places">
          {r.settings}
        </Link>
      </p>
      <div className="zone">
        <h2>{es.pantry.places[place]}</h2>
        <p>{r.step(step + 1, PLACES.length)}</p>
      </div>

      {GROUPS.map((group) => {
        const foods = here.filter((food) => food.group === group);
        if (foods.length === 0) return null;
        return (
          <section key={group} className="group">
            <h3>{r.groups[group]}</h3>
            <div className="chips">
              {foods.map((food) => {
                const mark = markOf(food.id);
                return (
                  <Chip key={food.id} food={food} mark={mark} onTap={() => setMarks({ ...marks, [food.id]: NEXT[mark] })} />
                );
              })}
            </div>
          </section>
        );
      })}

      {failed && (
        <p className="alert" role="alert">
          {r.error}
        </p>
      )}
      <div className="bar">
        <p className="bar-count" role="status">
          {marked.length ? r.chosen(marked.length) : r.nothing}
        </p>
        {step > 0 && (
          <button type="button" className="button is-quiet" onClick={() => move(step - 1)}>
            {r.back}
          </button>
        )}
        {last ? (
          <button type="button" className="button" disabled={saving || marked.length === 0} onClick={() => void save()}>
            {r.save}
          </button>
        ) : (
          <button type="button" className="button" onClick={() => move(step + 1)}>
            {r.next(es.pantry.places[PLACES[step + 1] ?? "pantry"])}
          </button>
        )}
      </div>
    </main>
  );
}
