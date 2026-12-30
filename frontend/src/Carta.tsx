import { useEffect, useState } from "react";
import { Link } from "react-router";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchCarta, signOut, type Account, type Carta as CartaData, type Dish } from "./api";
import { Egg } from "./Egg";
import { forget, listOrCopy } from "./outbox";
import { dayLine, es, listed } from "./strings";

const t = es.carta;

export function Top({ day }: { day?: string }) {
  return (
    <header className="top">
      <img className="logo" src="/brand/goodfood.svg" alt="goodfood" width="349" height="141" />
      {day && <time dateTime={day}>{dayLine(day)}</time>}
    </header>
  );
}

/** A row of the menu. Its name is the link to the dish, and the whole row is its target. */
function DishRow({ dish, guest }: { dish: Dish; guest?: number }) {
  // With the guest at the table the dish opens vegetarian and for one portion more, as the carta weighed it.
  return (
    <li className="dish">
      <Egg have={dish.have} size={34} />
      <Link className="dish-name" to={guest ? `/plato/${dish.id}?vegetariano=1&raciones=${guest}` : `/plato/${dish.id}`}>
        {dish.name}
      </Link>
      <span className="dish-time">{t.minutes(dish.hands_on_min)}</span>
      <span className={`dish-why is-${dish.reason_kind}`}>
        {dish.total_min ? <span className="dish-total">{t.total(dish.total_min)} </span> : null}
        {dish.reason}.<span className="visually-hidden"> {dish.have >= 1 ? t.haveAll : t.haveSome}</span>
      </span>
    </li>
  );
}

function Dishes({ title, dishes, guest }: { title: string; dishes: Dish[]; guest?: number }) {
  if (dishes.length === 0) return null;
  return (
    <section>
      <h2>{title}</h2>
      <ul className="dishes">
        {dishes.map((dish) => (
          <DishRow key={dish.id} dish={dish} guest={guest} />
        ))}
      </ul>
    </section>
  );
}

/** Whose session this is, and the way out of it. It closes every screen it is on, quietly. */
function Session() {
  const client = useQueryClient();
  const account = client.getQueryData<Account>(["account"]);
  if (!account?.name) return null;

  async function leave() {
    try {
      await signOut();
    } finally {
      forget();
      client.setQueryData<Account>(["account"], (known) => known && { ...known, signed_in: false, name: null });
      client.removeQueries({ predicate: (query) => query.queryKey[0] !== "account" });
    }
  }

  return (
    <p className="note quiet">
      <Link className="quiet-link" to="/ajustes">
        {es.settings.link}
      </Link>
      . {es.account.signedInAs(account.name)}{" "}
      <button type="button" className="quiet-button is-muted" onClick={() => void leave()}>
        {es.account.signOut}
      </button>
    </p>
  );
}

/** When the home is running out, the carta says so and leads to the list, which is already made. */
function Trip() {
  const { data } = useQuery({ queryKey: ["shopping"], queryFn: listOrCopy });
  if (!data?.list.worth) return null;
  return (
    <p className="range-note">
      {data.list.call}{" "}
      <Link className="text-link" to="/compra">
        {t.seeList}
      </Link>
    </p>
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
          <Link className="button" to="/despensa/repaso">
            {t.tell}
          </Link>
        </div>
        <Session />
      </main>
    );
  }

  const forGuest = carta.guest_eats ? carta.portions : undefined;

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
          <Trip />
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
          <Dishes title={t.soon} dishes={carta.dishes.filter((dish) => dish.soon)} guest={forGuest} />
          <Dishes title={t.later} dishes={carta.dishes.filter((dish) => !dish.soon)} guest={forGuest} />
          <p className="note">{t.handsOn}</p>
          <p className="note">{t.season(listed(carta.season))}</p>
        </>
      )}
      <Session />
    </main>
  );
}
