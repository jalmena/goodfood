import { useEffect, useRef, useState, useSyncExternalStore, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchFoods, list, takeBack, tellSeen, type Food, type Planned, type Shop, type ShopLine, type Unsent } from "../../lib/api";
import { Egg, YOLK } from "../../design-system/components/Egg";
import { flush, listOrCopy, newId, say, waiting, watch, withUnsent } from "../../lib/outbox";
import { Said, type Saying } from "../../design-system/components/Said";
import { capital, es, fold, listed, short } from "../../lib/strings";

const c = es.shopping;
const SHOPS: Shop[] = ["greengrocer", "supermarket", "other"];
/** How often the page tries again to send what is waiting, while something is. */
const TRY_AGAIN_MS = 20_000;

/**
 * A line of the list, read like a row of the menu. While shopping its name ticks it, and the whole row is the
 * target. While the list is being touched up its name opens what can be done with it instead.
 */
function Row({
  line,
  editing,
  open,
  onTick,
  onToggle,
  children,
}: {
  line: ShopLine;
  editing: boolean;
  open: boolean;
  onTick: () => void;
  onToggle: () => void;
  children: ReactNode;
}) {
  const touching = editing && !line.bought;
  return (
    <li className={line.bought ? "shelf is-bought" : "shelf is-wanted"}>
      <div className="shelf-row">
        <Egg have={line.bought ? YOLK.some : 0} size={30} />
        <button
          type="button"
          className={line.reads ? "shelf-name" : "shelf-name is-undated"}
          aria-pressed={touching ? undefined : line.bought}
          aria-expanded={touching ? open : undefined}
          onClick={touching ? onToggle : onTick}
        >
          {capital(line.name)}
        </button>
        <span className="shelf-days is-hurry">{line.reads}</span>
        {line.reason && !line.bought && <span className="shelf-note">{line.reason}</span>}
      </div>
      {touching && open && children}
    </li>
  );
}

/**
 * A dish the list is made for, read as a row of the menu: how much of it is already at home, its minutes of
 * work, and under its name what it lacks.
 */
function DishRow({ dish, editing, onRefuse }: { dish: Planned; editing: boolean; onRefuse: () => void }) {
  return (
    <li className="dish">
      <Egg have={dish.have} size={34} />
      <Link className="dish-name" to={`/dishes/${dish.id}`}>
        {dish.name}
      </Link>
      <span className="dish-time">{es.menu.minutes(dish.hands_on_min)}</span>
      <span className="dish-why">{dish.says}.</span>
      {editing && (
        <div className="editor" role="group" aria-label={c.about(dish.name)}>
          <button type="button" className="choice" onClick={onRefuse}>
            {c.notThisDish}
          </button>
        </div>
      )}
    </li>
  );
}

export function ShoppingPage() {
  const client = useQueryClient();
  const { data, isPending, isError, refetch } = useQuery({ queryKey: ["shopping"], queryFn: listOrCopy });
  const unsent = useSyncExternalStore(watch, waiting);
  const [editing, setEditing] = useState(false);
  const [open, setOpen] = useState<string>();
  const [text, setText] = useState("");
  const [saying, setSaying] = useState<Saying>();
  const [failed, setFailed] = useState(false);
  const back = useRef<() => void>(undefined);
  const wanted = text.trim();
  const found = useQuery({
    queryKey: ["foods", wanted],
    queryFn: () => fetchFoods(wanted),
    enabled: wanted.length >= 2,
  });

  /** What changes when the list does: the list, and the pantry and everything built on it. */
  const refresh = () =>
    Promise.all(["shopping", "pantry", "menu", "dish"].map((key) => client.invalidateQueries({ queryKey: [key] })));

  // When the phone finds its way back home, what was waiting goes out and the list is read again.
  useEffect(() => {
    const again = () => {
      if (waiting().length > 0 || document.visibilityState === "visible") {
        void flush().then(() => client.invalidateQueries({ queryKey: ["shopping"] }));
      }
    };
    const timer = window.setInterval(() => waiting().length > 0 && again(), TRY_AGAIN_MS);
    window.addEventListener("online", again);
    document.addEventListener("visibilitychange", again);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("online", again);
      document.removeEventListener("visibilitychange", again);
    };
  }, [client]);

  /** Say something about the list, and what to show for it: a line that confirms it, with its way back. */
  async function tell(change: Unsent, said?: string, undo?: Unsent) {
    setFailed(false);
    try {
      const heard = await say(change);
      if (said) {
        back.current = undo ? () => void tell(undo, es.said.undone) : undefined;
        setSaying({ text: said, groupId: undo ? "back" : undefined });
      }
      setOpen(undefined);
      if (heard) await refresh();
    } catch {
      setFailed(true);
    }
  }

  const tick = (line: ShopLine) => {
    if (line.food) return tell(line.bought ? list.untick(line.food.id) : list.tick(line.food.id, line.amount));
    if (line.item_id) return tell(line.bought ? list.untickItem(line.item_id) : list.tickItem(line.item_id));
  };

  function add(line: { food?: Food; words?: string }) {
    const id = newId();
    const name = line.food?.name ?? line.words ?? "";
    const key = line.food?.id ?? `own:${id}`;
    // Until the server answers, a new line waits under "other things": only the server knows its shop.
    const shows: ShopLine = {
      key,
      food: line.food ?? null,
      name,
      amount: null,
      reads: "",
      shop: "other",
      why: "own",
      reason: "",
      dishes: [],
      bought: false,
      item_id: id,
    };
    const wish = line.food ? { id, food_id: line.food.id } : { id, text: name };
    setText("");
    void tell(list.add(wish, shows), es.said.listed(name), list.remove(id));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (wanted.length === 0) return;
    const named = found.data?.find((food) => fold(food.name) === fold(wanted));
    add(named ? { food: named } : { words: wanted });
  }

  /** It is at home already: goodfood believed otherwise, and now knows. */
  async function haveIt(food: Food) {
    setFailed(false);
    try {
      const change = await tellSeen(food.id, "some");
      back.current = () => void takeBack(change.group_id).then(refresh, () => setFailed(true));
      setSaying({ text: es.said.atHome(food.name), groupId: "back" });
      setOpen(undefined);
      await refresh();
    } catch {
      setFailed(true);
    }
  }

  if (!data) {
    return (
      <main className="page" aria-busy={isPending}>
        <h1>{c.title}</h1>
        {isError ? (
          <div className="state">
            <p role="alert">{c.error}</p>
            <button type="button" className="button" onClick={() => void refetch()}>
              {es.common.retry}
            </button>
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

  const shopping = withUnsent(data.list, unsent);
  const toBuy = shopping.lines.filter((line) => !line.bought).length;
  const touchable = shopping.lines.length + shopping.dishes.length > 0;
  const touchUp = () => {
    setEditing(!editing);
    setOpen(undefined);
  };
  const options = (line: ShopLine) => (
    <div className="editor" role="group" aria-label={c.about(line.name)}>
      {line.dishes.length > 0 && <p className="editor-note">{c.askedBy(listed(line.dishes))}</p>}
      {line.item_id ? (
        <button
          type="button"
          className="choice"
          onClick={() => void tell(list.remove(line.item_id ?? ""), es.said.unlisted(line.name))}
        >
          {c.remove}
        </button>
      ) : (
        <button
          type="button"
          className="choice"
          onClick={() => void tell(list.refuseFood(line.key), es.said.unlisted(line.name), list.acceptFood(line.key))}
        >
          {c.notThis}
        </button>
      )}
      {line.food && (
        <button type="button" className="choice" onClick={() => void haveIt(line.food as Food)}>
          {c.haveIt}
        </button>
      )}
    </div>
  );

  return (
    <main className="page">
      <div className="title">
        <h1>{c.title}</h1>
        {touchable && (
          <button type="button" className="quiet-button is-muted" aria-pressed={editing} onClick={touchUp}>
            {editing ? c.done : c.edit}
          </button>
        )}
      </div>
      <p className="lead">{shopping.pantry_known ? shopping.says : c.unknown}</p>
      {!shopping.pantry_known && (
        <p className="actions">
          <Link className="button" to="/pantry/review">
            {c.review}
          </Link>
        </p>
      )}
      {(!data.live || unsent.length > 0) && (
        <p className="alert" role="status">
          {c.offline}
          {unsent.length > 0 && ` ${c.unsent(unsent.length)}`}
        </p>
      )}

      <form className="add" onSubmit={submit}>
        <label htmlFor="add">{c.add}</label>
        <input
          id="add"
          type="search"
          value={text}
          placeholder={c.addHint}
          autoComplete="off"
          enterKeyHint="done"
          maxLength={80}
          onChange={(event) => setText(event.target.value)}
        />
      </form>
      {wanted.length >= 2 && (
        <div className="offers">
          {found.data?.slice(0, 6).map((food) => (
            <button key={food.id} type="button" className="choice" onClick={() => add({ food })}>
              {capital(food.name)}
            </button>
          ))}
          <button type="button" className="choice" onClick={() => add({ words: wanted })}>
            {c.asWritten(short(wanted))}
          </button>
        </div>
      )}
      {failed && (
        <p className="alert" role="alert">
          {c.failed}
        </p>
      )}

      {SHOPS.map((shop) => {
        const here = shopping.lines.filter((line) => line.shop === shop);
        if (here.length === 0) return null;
        return (
          <section key={shop}>
            <h2>{c.shops[shop]}</h2>
            <ul className="shelves">
              {here.map((line) => (
                <Row
                  key={line.key}
                  line={line}
                  editing={editing}
                  open={open === line.key}
                  onTick={() => void tick(line)}
                  onToggle={() => setOpen(open === line.key ? undefined : line.key)}
                >
                  {options(line)}
                </Row>
              ))}
            </ul>
          </section>
        );
      })}
      {shopping.lines.length === 0 && shopping.pantry_known && <p className="note">{c.nothing}</p>}
      {toBuy > 0 && shopping.pantry_known && <p className="note">{c.after(shopping.days_after)}</p>}

      {shopping.dishes.length > 0 && (
        <section>
          <h2>{c.dishes}</h2>
          <ul className="dishes">
            {shopping.dishes.map((dish) => (
              <DishRow
                key={dish.id}
                dish={dish}
                editing={editing}
                onRefuse={() =>
                  void tell(list.refuseDish(dish.id), es.said.unlisted(dish.name), list.acceptDish(dish.id))
                }
              />
            ))}
          </ul>
        </section>
      )}

      {/* While the list is touched up, the way out is always in sight, with what was just said above it. */}
      <div className="foot">
        <Said saying={saying} onUndo={() => back.current?.()} />
        {editing && (
          <div className="bar">
            <p className="bar-count">{c.editLead}</p>
            <button type="button" className="button" onClick={touchUp}>
              {c.done}
            </button>
          </div>
        )}
      </div>
    </main>
  );
}
