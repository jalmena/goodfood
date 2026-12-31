import { useEffect, useMemo, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { addDiner, changeDiner, fetchDiners, fetchFoods, removeDiner, type Diet, type Diner, type Goal, type Profile } from "../../lib/api";
import { capital, es } from "../../lib/strings";

const c = es.diners;
const DIETS: Diet[] = ["omnivore", "pescatarian", "vegetarian", "vegan"];
const APPETITES = [0.75, 1, 1.25, 1.5, 2];
const GOALS: Goal[] = ["health", "maintain", "lose", "gain"];
/** How long a guest is here for: one who comes often is kept, one who comes today leaves the list tomorrow. */
const COMES = ["often", "today"];
const ALLERGENS = Object.keys(c.allergens);
const NEW: Profile = { name: "", diet: "omnivore", appetite: 1, goal: "health", allergies: [], dislikes: [] };

/** One answer out of a few, as a row of pills. */
function Choice<Value extends string | number>({
  label,
  hint,
  options,
  value,
  names,
  onChange,
}: {
  label: string;
  hint?: string;
  options: Value[];
  value: Value;
  names: Record<string, string>;
  onChange: (value: Value) => void;
}) {
  return (
    <section>
      <h2>{label}</h2>
      {hint && <p className="lead">{hint}</p>}
      <div className="offers" role="group" aria-label={label}>
        {options.map((option) => (
          <button
            key={option}
            type="button"
            className="choice"
            aria-pressed={option === value}
            onClick={() => onChange(option)}
          >
            {names[String(option)]}
          </button>
        ))}
      </div>
    </section>
  );
}

/** Who somebody is at the table: how they eat, how much, what for and what they must not be served. */
export function DinerPage() {
  const { id = "" } = useParams();
  const [asked] = useSearchParams();
  const fresh = id === "new";
  // Somebody who eats today and is not on the list: the menu sends here, and gets them back at the table.
  const today = fresh && asked.get("today") === "1";
  const home = today ? "/" : "/settings";
  const navigate = useNavigate();
  const client = useQueryClient();
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["diners"], queryFn: fetchDiners });
  const known = data?.find((diner) => diner.id === id);
  // What the form starts from: nothing for a new guest, and what is known of a diner once it arrives.
  const start = useMemo<Profile | undefined>(
    () => (fresh ? { ...NEW, just_today: today } : known && { ...known, just_today: known.only_on !== null }),
    [fresh, today, known],
  );
  const [profile, setProfile] = useState<Profile>();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  // Whether the guest's leaving is being asked about: one tap opens the question, a second one answers it.
  const [leaving, setLeaving] = useState(false);
  const wanted = text.trim();
  const found = useQuery({ queryKey: ["foods", wanted], queryFn: () => fetchFoods(wanted), enabled: wanted.length >= 2 });
  // The names of the foods somebody dislikes, which the profile keeps only by their id.
  const foods = useQuery({ queryKey: ["foods"], queryFn: () => fetchFoods(), staleTime: Infinity });

  useEffect(() => {
    if (!profile && start) setProfile(start);
  }, [profile, start]);

  const back = (
    <Link className="back" to={home}>
      {today ? es.dish.back : c.back}
    </Link>
  );

  if (!profile) {
    return (
      <main className="page" aria-busy={isPending}>
        {back}
        {isError || (data && !known && !fresh) ? (
          <div className="state">
            <p role="alert">{isError ? c.error : c.gone}</p>
            {isError && (
              <button type="button" className="button" onClick={() => void refetch()}>
                {es.common.retry}
              </button>
            )}
          </div>
        ) : (
          <>
            <p className="visually-hidden" role="status">
              {c.loading}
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

  const set = (change: Partial<Profile>) => setProfile({ ...profile, ...change });
  // Whether the form holds something the server does not: what a tap on the way back would lose.
  const dirty = JSON.stringify(profile) !== JSON.stringify(start);
  const toggle = (list: string[], one: string) => (list.includes(one) ? list.filter((other) => other !== one) : [...list, one]);
  const nameOf = (foodId: string) => capital(foods.data?.find((food) => food.id === foodId)?.name ?? foodId);
  const owner = (known as Diner | undefined)?.kind === "owner";

  /** What changes when a diner does: who can be switched on at the menu, and every dish weighed for them. */
  const refresh = () =>
    Promise.all(["diners", "menu", "dish", "shopping"].map((key) => client.invalidateQueries({ queryKey: [key] })));

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFailed(false);
    try {
      const said = { ...profile, name: (profile?.name ?? "").trim() } as Profile;
      const saved = await (fresh ? addDiner(said) : changeDiner(id, said));
      await refresh();
      // Whoever was added from the menu to eat today is at the table when the menu comes back.
      void navigate(today ? `/?with=${saved.id}` : "/settings");
    } catch {
      setFailed(true);
      setBusy(false);
    }
  }

  async function remove() {
    setBusy(true);
    setFailed(false);
    try {
      await removeDiner(id);
      await refresh();
      void navigate("/settings");
    } catch {
      setFailed(true);
      setBusy(false);
    }
  }

  return (
    <main className="page">
      {back}
      <h1>{fresh ? c.newGuest : (known?.name ?? profile.name)}</h1>
      <form onSubmit={(event) => void save(event)}>
        <div className="form">
          <div className="field">
            <label htmlFor="name">{c.name}</label>
            <input
              id="name"
              name="name"
              autoComplete="off"
              required
              maxLength={40}
              value={profile.name}
              onChange={(event) => set({ name: event.target.value })}
            />
          </div>
        </div>

        {/* Asked of a new guest and of one who is here for the day. Somebody who comes often is not made to
            leave tomorrow by a pill and "Guardar": the way out for them is "Ya no viene", which asks. */}
        {!owner && (fresh || known?.only_on != null) && (
          <Choice
            label={c.comes}
            hint={c.comesHint}
            options={COMES}
            value={profile.just_today ? "today" : "often"}
            names={c.comesNames}
            onChange={(comes) => set({ just_today: comes === "today" })}
          />
        )}
        <Choice label={c.diet} options={DIETS} value={profile.diet} names={c.diets} onChange={(diet) => set({ diet })} />
        <Choice
          label={c.appetite}
          hint={c.appetiteHint}
          options={APPETITES}
          value={profile.appetite}
          names={c.appetites}
          onChange={(appetite) => set({ appetite })}
        />
        {/* What somebody wants from their food is asked of the owner alone: the week that follows it is theirs.
            Of a guest it would be a question whose answer changes nothing. */}
        {owner && (
          <Choice label={c.goal} hint={c.goalHint} options={GOALS} value={profile.goal} names={c.goals} onChange={(goal) => set({ goal })} />
        )}

        <section>
          <h2>{c.allergies}</h2>
          <p className="lead">{c.allergiesHint}</p>
          <div className="offers" role="group" aria-label={c.allergies}>
            {ALLERGENS.map((allergen) => (
              <button
                key={allergen}
                type="button"
                className="choice"
                aria-pressed={profile.allergies.includes(allergen)}
                onClick={() => set({ allergies: toggle(profile.allergies, allergen) })}
              >
                {(c.allergens as Record<string, string>)[allergen]}
              </button>
            ))}
          </div>
        </section>

        <section>
          <h2>{c.dislikes}</h2>
          <p className="lead">{c.dislikesHint}</p>
          {profile.dislikes.length > 0 && (
            <div className="offers" role="group" aria-label={c.dislikes}>
              {profile.dislikes.map((foodId) => (
                <button
                  key={foodId}
                  type="button"
                  className="choice"
                  aria-pressed="true"
                  onClick={() => set({ dislikes: toggle(profile.dislikes, foodId) })}
                >
                  {nameOf(foodId)}
                </button>
              ))}
            </div>
          )}
          <div className="add">
            <label htmlFor="find">{c.find}</label>
            <input
              id="find"
              type="search"
              value={text}
              placeholder={c.findHint}
              autoComplete="off"
              enterKeyHint="search"
              onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => event.key === "Enter" && event.preventDefault()}
            />
          </div>
          {wanted.length >= 2 && (
            <div className="offers">
              {found.data
                ?.filter((food) => !profile.dislikes.includes(food.id))
                .slice(0, 6)
                .map((food) => (
                  <button
                    key={food.id}
                    type="button"
                    className="choice"
                    onClick={() => {
                      set({ dislikes: [...profile.dislikes, food.id] });
                      setText("");
                    }}
                  >
                    {capital(food.name)}
                  </button>
                ))}
              {found.data?.length === 0 && <p className="quiet">{c.nothingFound}</p>}
            </div>
          )}
        </section>

        {failed && (
          <p className="alert" role="alert">
            {c.failed}
          </p>
        )}
        {/* Saving stays in sight however long the form is, and says when there is something to save. */}
        <div className="bar">
          <p className="bar-count" role="status">
            {dirty ? c.unsaved : ""}
          </p>
          <button type="submit" className="button" disabled={busy || !dirty}>
            {c.save}
          </button>
        </div>
      </form>
      {!fresh && !owner && (
        <section>
          {leaving ? (
            <>
              <p className="note">{c.removeAsk(known?.name ?? profile.name)}</p>
              <p className="actions">
                <button type="button" className="button" disabled={busy} onClick={() => void remove()}>
                  {c.removeYes}
                </button>
                <button type="button" className="button is-quiet" disabled={busy} onClick={() => setLeaving(false)}>
                  {c.removeNo}
                </button>
              </p>
            </>
          ) : (
            <p className="actions">
              <button type="button" className="button is-quiet" disabled={busy} onClick={() => setLeaving(true)}>
                {c.remove}
              </button>
            </p>
          )}
        </section>
      )}
    </main>
  );
}
