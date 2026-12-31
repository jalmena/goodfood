import { useState } from "react";
import { Link } from "react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchBackups, fetchDiners, fetchKitchen, tellKitchen, type Diner, type Kitchen } from "../../lib/api";
import { daysSince, es } from "../../lib/strings";

const s = es.settings;
/** The most portions a household may say it cooks at a time, and the days a trip may be for. The server holds the same lines. */
const MOST_PORTIONS = 8;
const HORIZON: [number, number] = [3, 10];
/** What a kitchen may have, in the order it is offered. */
const EQUIPMENT = Object.keys(s.equipment);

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

/** A diner, as the settings list them: the name leads to the profile, and a line says what it holds. */
function Person({ diner }: { diner: Diner }) {
  const g = es.diners;
  const [diet, appetite] = [g.diets[diner.diet] ?? "", g.appetites[String(diner.appetite)] ?? ""];
  // Of a guest for today, the line says the one thing with a date on it, and in one piece.
  const said =
    diner.kind === "owner"
      ? g.summary(diet, appetite, g.goals[diner.goal] ?? "")
      : diner.only_on
        ? g.summaryToday(diet, appetite)
        : g.summaryGuest(diet, appetite);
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

/**
 * What is this household's own: who eats in it and how it cooks and shops. Where it keeps each food is a
 * list long enough to have a screen to itself, and this one leads there.
 */
export function SettingsPage() {
  const client = useQueryClient();
  const kitchen = useQuery({ queryKey: ["kitchen"], queryFn: fetchKitchen });
  const diners = useQuery({ queryKey: ["diners"], queryFn: fetchDiners });
  // How the backups are is worth a line when it can be had, and never holds the settings back.
  const backups = useQuery({ queryKey: ["backups"], queryFn: fetchBackups, retry: false });
  const [failed, setFailed] = useState(false);
  const loading = kitchen.isPending || diners.isPending;
  const broken = kitchen.isError || diners.isError;

  /** The figure itself says it was heard: it only moves once the server has it. */
  async function say(said: Partial<Kitchen>) {
    setFailed(false);
    try {
      client.setQueryData(["kitchen"], await tellKitchen(said));
      // How the household cooks and shops changes what a dish opens at, what the menu weighs and what the list plans.
      await Promise.all(["menu", "dish", "shopping"].map((key) => client.invalidateQueries({ queryKey: [key] })));
    } catch {
      setFailed(true);
    }
  }

  return (
    <main className="page" aria-busy={loading}>
      <Link className="back" to="/">
        {es.dish.back}
      </Link>
      <h1>{s.title}</h1>
      {broken && (
        <div className="state">
          <p role="alert">{s.error}</p>
          <button
            type="button"
            className="button"
            onClick={() => {
              void kitchen.refetch();
              void diners.refetch();
            }}
          >
            {es.common.retry}
          </button>
        </div>
      )}
      {loading && !broken && (
        <>
          <p className="visually-hidden" role="status">
            {s.loading}
          </p>
          <div className="bones" aria-hidden="true">
            <div className="bone" />
            <div className="bone" />
            <div className="bone" />
          </div>
        </>
      )}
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
              onChange={(portions) => void say({ portions })}
            />
          </section>
          <section>
            <h2>{s.kitchen}</h2>
            <p className="lead">{s.kitchenLead}</p>
            <div className="offers" role="group" aria-label={s.kitchen}>
              {EQUIPMENT.map((name) => {
                const has = kitchen.data.equipment.includes(name);
                const without = kitchen.data.equipment.filter((one) => one !== name);
                return (
                  <button
                    key={name}
                    type="button"
                    className="choice"
                    aria-pressed={has}
                    onClick={() => void say({ equipment: has ? without : [...without, name] })}
                  >
                    {s.equipment[name]}
                  </button>
                );
              })}
            </div>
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
              onChange={(horizon) => void say({ horizon })}
            />
          </section>
        </>
      )}
      {failed && (
        <p className="alert" role="alert">
          {s.failed}
        </p>
      )}
      {!loading && (
        <section>
          <h2>{s.pantry}</h2>
          <ul className="shelves is-plain">
            <li className="shelf">
              <div className="shelf-row">
                <Link className="shelf-name is-undated" to="/settings/places">
                  {s.places}
                </Link>
                <span className="shelf-note">{s.placesNote}</span>
              </div>
            </li>
          </ul>
        </section>
      )}
      {/* The backups look after themselves. This says when the last one was made, and the two things that are
          the owner's to do with them. A night without one is said as what it is, a fault of the server. */}
      {backups.data?.on && (
        <section>
          <h2>{s.backups}</h2>
          <p className="lead">{s.backupsLead}</p>
          {backups.data.late ? (
            <p className="alert" role="alert">
              {backups.data.latest ? s.backupsLate(daysSince(backups.data.latest.at)) : s.backupsFailing}
            </p>
          ) : (
            <p className="note first">
              {backups.data.latest
                ? s.backupsLatest(daysSince(backups.data.latest.at), backups.data.count)
                : s.backupsNone(backups.data.hour)}
            </p>
          )}
          <p className="note quiet">{backups.data.key === "own" ? s.backupsOwnKey : s.backupsPassphrase}</p>
        </section>
      )}
    </main>
  );
}
