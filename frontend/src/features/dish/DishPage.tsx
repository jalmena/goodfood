import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchDish, takeBack, tellCooked, type Line, type Made } from "../../lib/api";
import { Egg } from "../../design-system/components/Egg";
import { Said, type Saying } from "../../design-system/components/Said";
import { es, listed } from "../../lib/strings";
import { CookedMoment } from "./CookedMoment";

const d = es.dish;
const MOST_PORTIONS = 8;
/**
 * The yolk of an ingredient: whole when it is all at home or something at home stands in for it, half when
 * there is not enough, none when it is missing.
 */
const YOLK: Record<Line["have"], number> = { all: 1, instead: 1, some: 0.5, none: 0, uncounted: 0 };

function Ingredient({ line }: { line: Line }) {
  return (
    <li className={`line is-${line.have}`}>
      {line.have === "uncounted" ? <span className="line-gap" /> : <Egg have={YOLK[line.have]} size={18} />}
      <span className="line-text">
        {line.text}
        {line.optional ? `, ${d.optional}` : ""}
        {line.have === "all" && <span className="visually-hidden">, {d.have.all}</span>}
      </span>
      {(line.have === "none" || line.have === "some") && !line.optional && (
        <span className="line-have">{d.have[line.have]}</span>
      )}
      {line.instead && <span className="line-instead">{line.instead}</span>}
      {line.check_label && <span className="line-label">{d.label}</span>}
    </li>
  );
}

/** One dish, as the cook reads it at the hob. */
export function DishPage() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const vegetarian = params.get("vegetarian") === "1";
  // The guests who eat it with the owner, by id. The menu names them when it leads here.
  const guests = (params.get("with") ?? "").split(",").filter(Boolean);
  const client = useQueryClient();
  // Until somebody asks for more or fewer, the server opens it with a meal for each of those who eat.
  const [portions, setPortions] = useState<number>();
  const [saying, setSaying] = useState<Saying>();
  // The cooking just said, while its moment is on the screen.
  const [made, setMade] = useState<Made>();
  const [telling, setTelling] = useState(false);
  const cook = useRef<HTMLButtonElement>(null);
  const [failed, setFailed] = useState(false);
  const { data: page, isPending, isError, refetch } = useQuery({
    queryKey: ["dish", id, vegetarian, portions ?? "as written", guests.join(",")],
    queryFn: () => fetchDish(id, vegetarian, portions, guests),
    placeholderData: keepPreviousData,
  });

  const refresh = () => Promise.all(["pantry", "menu", "dish"].map((key) => client.invalidateQueries({ queryKey: [key] })));

  /**
   * The dish was cooked: the moment covers the screen, says so and asks what only the cook knows. The button
   * waits while the server is told, so a second tap with a wet thumb does not cook the dish twice.
   */
  async function cooked(served: number) {
    if (telling) return;
    setTelling(true);
    setFailed(false);
    try {
      setMade(await tellCooked(id, vegetarian, served, guests));
      setSaying(undefined);
      await refresh();
    } catch {
      setFailed(true);
    } finally {
      setTelling(false);
    }
  }

  /** The moment is over. What was said in it may have changed the pantry and what the dish remembers. */
  function leave() {
    setMade(undefined);
    void refresh();
  }

  // When the moment goes, the focus goes back to where the cook left it, and not to the top of the page.
  const shown = useRef(false);
  useEffect(() => {
    if (made) shown.current = true;
    else if (shown.current) {
      shown.current = false;
      cook.current?.focus();
    }
  }, [made]);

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

  if (!page) {
    return (
      <main className="page" aria-busy={isPending}>
        <Link className="back" to="/">
          {d.back}
        </Link>
        {isError ? (
          <div className="state">
            <p role="alert">{d.error}</p>
            <button type="button" className="button" onClick={() => void refetch()}>
              {es.common.retry}
            </button>
          </div>
        ) : (
          <>
            <p className="visually-hidden" role="status">
              {d.loading}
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
      <Link className="back" to="/">
        {d.back}
      </Link>
      <h1>{page.name}</h1>
      <p className="lead">
        {d.work(page.hands_on_min, page.total_min)} {page.needs.length > 0 && d.needs(listed(page.needs))}
      </p>
      {!page.cooked_here && <p className="note first quiet">{d.untried}</p>}
      {page.last_time && <p className="note first">{page.last_time}</p>}
      {page.other && guests.length === 0 && (
        <p className="lead">
          {page.vegetarian ? d.asWritten(page.other) : d.asVegetarian(page.other)}{" "}
          <Link className="text-link" to={vegetarian ? `/dishes/${id}` : `/dishes/${id}?vegetarian=1`}>
            {d.seeOther}
          </Link>
        </p>
      )}

      <div className="portions" role="group" aria-label={d.portions}>
        <span>{d.portions}</span>
        <button
          type="button"
          className="round"
          aria-label={d.fewer}
          disabled={page.portions <= 1}
          onClick={() => setPortions(page.portions - 1)}
        >
          −
        </button>
        <output aria-live="polite">{page.portions}</output>
        <button
          type="button"
          className="round"
          aria-label={d.more}
          disabled={page.portions >= MOST_PORTIONS}
          onClick={() => setPortions(page.portions + 1)}
        >
          +
        </button>
      </div>
      {page.sized && <p className="note first">{page.sized}.</p>}

      <h2>{d.ingredients}</h2>
      <ul className="lines">
        {page.ingredients.map((line) => (
          <Ingredient key={line.food_id} line={line} />
        ))}
      </ul>

      <h2>{d.steps}</h2>
      {page.ingredients.some((line) => line.instead) && <p className="note first">{d.adapted}</p>}
      <ol className="steps">
        {page.steps.map((step, index) => (
          <li key={index}>
            <p>{step.text}</p>
            {step.oven && <p className="oven">{step.oven}</p>}
          </li>
        ))}
      </ol>

      {page.technique && (
        <aside className="technique">
          <h2>{d.technique}</h2>
          <p>{page.technique}</p>
        </aside>
      )}

      {failed && (
        <p className="alert" role="alert">
          {d.failed}
        </p>
      )}
      <p className="actions">
        <button ref={cook} type="button" className="button" disabled={telling} onClick={() => void cooked(page.portions)}>
          {d.cooked}
        </button>
      </p>
      <Said saying={saying} onUndo={(groupId) => void undo(groupId)} />
      {made && (
        <CookedMoment
          name={page.name}
          minutes={page.hands_on_min}
          made={made}
          onClose={leave}
          onUndo={() => {
            setMade(undefined);
            void undo(made.group_id);
          }}
        />
      )}
    </main>
  );
}
