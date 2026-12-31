import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Egg } from "../../design-system/components/Egg";
import { Top } from "../../design-system/components/Top";
import { fetchMenu, signOut, tellVerdict, type Account, type Dish, type Liking, type Menu } from "../../lib/api";
import { forget, listOrCopy } from "../../lib/outbox";
import { es, listed } from "../../lib/strings";

const t = es.menu;
const LIKINGS: Liking[] = ["again", "fine", "no"];

/** A row of the menu. Its name is the link to the dish, and the whole row is its target. */
function DishRow({ dish, guests }: { dish: Dish; guests: string[] }) {
  // With guests at the table the dish opens for all of them, as the menu weighed it: the server knows how.
  return (
    <li className="dish">
      <Egg have={dish.have} size={34} />
      <Link className="dish-name" to={guests.length ? `/dishes/${dish.id}?with=${guests.join(",")}` : `/dishes/${dish.id}`}>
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

function Dishes({ title, dishes, guests }: { title: string; dishes: Dish[]; guests: string[] }) {
  if (dishes.length === 0) return null;
  return (
    <section>
      <h2>{title}</h2>
      <ul className="dishes">
        {dishes.map((dish) => (
          <DishRow key={dish.id} dish={dish} guests={guests} />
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
      <Link className="quiet-link" to="/settings">
        {es.settings.link}
      </Link>
      . {es.account.signedInAs(account.name)}{" "}
      <button type="button" className="quiet-button is-muted" onClick={() => void leave()}>
        {es.account.signOut}
      </button>
    </p>
  );
}

/** When the home is running out, the menu says so and leads to the list, which is already made. */
function Trip() {
  const { data } = useQuery({ queryKey: ["shopping"], queryFn: listOrCopy });
  if (!data?.list.worth) return null;
  return (
    <p className="range-note">
      {data.list.call}{" "}
      <Link className="text-link" to="/shopping">
        {t.seeList}
      </Link>
    </p>
  );
}

/**
 * One more question about the dish cooked last, when nobody said how it was: by now it has been eaten. It is
 * asked once. Any answer, and not answering, takes it off the menu for good.
 */
function Asked({ ask }: { ask: NonNullable<Menu["ask"]> }) {
  const client = useQueryClient();
  const [failed, setFailed] = useState(false);

  async function tell(told: { liking?: Liking; passed?: boolean }) {
    setFailed(false);
    try {
      await tellVerdict(ask.group_id, told);
      // The menu no longer carries the question, and what was said may move the dish on it.
      await Promise.all(["menu", "dish"].map((key) => client.invalidateQueries({ queryKey: [key] })));
    } catch {
      setFailed(true);
    }
  }

  return (
    <section className="asked" aria-label={t.askHow}>
      <p className="asked-how">{t.askHow}</p>
      <p className="asked-name">{ask.name}</p>
      <div className="offers" role="group" aria-label={t.askHow}>
        {LIKINGS.map((one) => (
          <button key={one} type="button" className="choice" onClick={() => void tell({ liking: one })}>
            {es.moment.likings[one]}
          </button>
        ))}
        <button type="button" className="quiet-button is-muted" onClick={() => void tell({ passed: true })}>
          {t.askLater}
        </button>
      </div>
      {failed && (
        <p className="alert flush" role="alert">
          {t.askFailed}
        </p>
      )}
    </section>
  );
}

/** The home screen: the menu of dishes for the coming days, and how many days the home holds. */
export function MenuPage() {
  // The guests who eat today, by their id. Somebody just added to eat today arrives named in the address.
  const [asked] = useSearchParams();
  const [eating, setEating] = useState<string[]>(() => (asked.get("with") ?? "").split(",").filter(Boolean));
  const [shown, setShown] = useState<Menu>();
  const [failed, setFailed] = useState(false);
  const { data, isPending, isError, isPlaceholderData, refetch } = useQuery({
    queryKey: ["menu", eating],
    queryFn: () => fetchMenu(eating),
    placeholderData: keepPreviousData,
  });

  // The last menu that really arrived stays on screen whatever happens next.
  useEffect(() => {
    if (data && !isPlaceholderData) setShown(data);
  }, [data, isPlaceholderData]);

  // A switch that could not be honoured goes back to what the screen shows, and says why.
  useEffect(() => {
    if (isError && shown) {
      setFailed(true);
      setEating(shown.diners.filter((seat) => seat.eats).map((seat) => seat.id));
    }
  }, [isError, shown]);

  const menu = data ?? shown;

  if (!menu) {
    return (
      <main className="menu" aria-busy={isPending}>
        <h1 className="visually-hidden">{es.tabs.menu}</h1>
        <Top />
        {isError ? (
          <div className="state">
            <p role="alert">{t.error}</p>
            <button type="button" className="button" onClick={() => void refetch()}>
              {es.common.retry}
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

  if (!menu.pantry_known) {
    return (
      <main className="menu">
        <h1 className="visually-hidden">{es.tabs.menu}</h1>
        <Top day={menu.day} />
        <div className="state">
          <p>{t.unknown}</p>
          <Link className="button" to="/pantry/review">
            {t.tell}
          </Link>
        </div>
        <Session />
      </main>
    );
  }

  const atTable = menu.diners.filter((seat) => seat.eats).map((seat) => seat.id);

  return (
    <main className="menu">
      <h1 className="visually-hidden">{es.tabs.menu}</h1>
      <Top day={menu.day} />

      <div className="range">
        <p className="range-figure">{menu.days}</p>
        <div>
          <p className="range-title">{t.daysOfMenu}</p>
          <div className="eggs">
            {Array.from({ length: menu.days }, (_, day) => (
              <Egg key={day} have={1} size={26} />
            ))}
          </div>
          <p className="range-note">{t.split(menu.fresh_days, menu.pantry_days)}</p>
          <Trip />
        </div>
      </div>

      {menu.diners.map((seat) => (
        <label key={seat.id} className="guest">
          {t.guestEats(seat.name)}
          <input
            className="switch"
            type="checkbox"
            role="switch"
            name={`guest-${seat.id}`}
            checked={eating.includes(seat.id)}
            onChange={(event) => {
              setFailed(false);
              setEating(event.target.checked ? [...eating, seat.id] : eating.filter((id) => id !== seat.id));
            }}
          />
        </label>
      ))}
      <p className="guest-more">
        <Link className="quiet-link" to="/settings/diners/new?today=1">
          {t.someoneElse}
        </Link>
      </p>
      {failed && (
        <p className="alert" role="alert">
          {t.error}
        </p>
      )}
      {menu.ask && <Asked key={menu.ask.group_id} ask={menu.ask} />}

      {menu.dishes.length === 0 ? (
        <p className="note">{t.empty}</p>
      ) : (
        <>
          <Dishes title={t.soon} dishes={menu.dishes.filter((dish) => dish.soon)} guests={atTable} />
          <Dishes title={t.later} dishes={menu.dishes.filter((dish) => !dish.soon)} guests={atTable} />
          <p className="note">{t.handsOn}</p>
          <p className="note">{t.season(listed(menu.season))}</p>
        </>
      )}
      <Session />
    </main>
  );
}
