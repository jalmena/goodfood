import { useEffect, useState } from "react";
import { Link } from "react-router";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { fetchCarta, type Carta as CartaData, type Dish } from "./api";
import { dayLine, es, listed } from "./strings";

const t = es.carta;

/** An egg seen from above. In a dish, the yolk grows with how much of it is already at home. */
function Egg({ have, size }: { have: number; size: number }) {
  return (
    <svg className="egg" viewBox="0 0 40 40" width={size} height={size} aria-hidden="true" focusable="false">
      <circle className="egg-white" cx="20" cy="20" r="18" />
      {have > 0 && <circle className="egg-yolk" cx="20" cy="20" r={8 * have} />}
    </svg>
  );
}

function Top({ day }: { day?: string }) {
  return (
    <header className="top">
      <img className="logo" src="/brand/goodfood.svg" alt="goodfood" width="349" height="141" />
      {day && <time dateTime={day}>{dayLine(day)}</time>}
    </header>
  );
}

function DishRow({ dish }: { dish: Dish }) {
  return (
    <li className="dish">
      <Egg have={dish.have} size={34} />
      <span className="dish-name">{dish.name}</span>
      <span className="dish-time">{t.minutes(dish.hands_on_min)}</span>
      <span className={`dish-why is-${dish.reason_kind}`}>
        {dish.total_min ? <span className="dish-total">{t.total(dish.total_min)} </span> : null}
        {dish.reason}.<span className="visually-hidden"> {dish.have >= 1 ? t.haveAll : t.haveSome}</span>
      </span>
    </li>
  );
}

function Dishes({ title, dishes }: { title: string; dishes: Dish[] }) {
  if (dishes.length === 0) return null;
  return (
    <section>
      <h2>{title}</h2>
      <ul className="dishes">
        {dishes.map((dish) => (
          <DishRow key={dish.id} dish={dish} />
        ))}
      </ul>
    </section>
  );
}

export function Carta() {
  const [guestEats, setGuestEats] = useState(false);
  const [shown, setShown] = useState<CartaData>();
  const [failed, setFailed] = useState(false);
  const { data, isPending, isError, isPlaceholderData, refetch } = useQuery({
    queryKey: ["carta", guestEats],
    queryFn: () => fetchCarta(guestEats),
    placeholderData: keepPreviousData,
  });

  // The last carta that really arrived stays on screen whatever happens next.
  useEffect(() => {
    if (data && !isPlaceholderData) setShown(data);
  }, [data, isPlaceholderData]);

  // A switch that could not be honoured goes back to what the screen shows, and says why.
  useEffect(() => {
    if (isError && shown) {
      setFailed(true);
      setGuestEats(shown.guest_eats);
    }
  }, [isError, shown]);

  const carta = data ?? shown;

  if (!carta) {
    return (
      <main className="carta" aria-busy={isPending}>
        <h1 className="visually-hidden">{es.tabs.carta}</h1>
        <Top />
        {isError ? (
          <div className="state">
            <p role="alert">{t.error}</p>
            <button type="button" className="button" onClick={() => void refetch()}>
              {t.retry}
            </button>
          </div>
        ) : (
          <>
            <p className="visually-hidden" role="status">
              {t.loading}
            </p>
            <div className="bones" aria-hidden="true">
              <div className="bone is-figure" />
              <div className="bone" />
              <div className="bone" />
              <div className="bone" />
            </div>
          </>
        )}
      </main>
    );
  }

  if (!carta.pantry_known) {
    return (
      <main className="carta">
        <h1 className="visually-hidden">{es.tabs.carta}</h1>
        <Top day={carta.day} />
        <div className="state">
          <p>{t.unknown}</p>
          <Link className="button" to="/despensa">
            {t.tell}
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="carta">
      <h1 className="visually-hidden">{es.tabs.carta}</h1>
      <Top day={carta.day} />

      <div className="range">
        <p className="range-figure">{carta.days}</p>
        <div>
          <p className="range-title">{t.daysOfCarta}</p>
          <div className="eggs">
            {Array.from({ length: carta.days }, (_, day) => (
              <Egg key={day} have={1} size={26} />
            ))}
          </div>
          <p className="range-note">{t.split(carta.fresh_days, carta.pantry_days)}</p>
        </div>
      </div>

      <label className="guest">
        {t.guestEats(carta.guest)}
        <input
          className="switch"
          type="checkbox"
          role="switch"
          name="guest"
          checked={guestEats}
          onChange={(event) => {
            setFailed(false);
            setGuestEats(event.target.checked);
          }}
        />
      </label>
      {failed && (
        <p className="alert" role="alert">
          {t.error}
        </p>
      )}

      {carta.dishes.length === 0 ? (
        <p className="note">{t.empty}</p>
      ) : (
        <>
          <Dishes title={t.soon} dishes={carta.dishes.filter((dish) => dish.soon)} />
          <Dishes title={t.later} dishes={carta.dishes.filter((dish) => !dish.soon)} />
          <p className="note">{t.handsOn}</p>
          <p className="note">{t.season(listed(carta.season))}</p>
        </>
      )}
    </main>
  );
}
