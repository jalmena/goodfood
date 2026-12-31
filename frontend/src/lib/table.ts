// Who eats today besides the owner. The cook says it on the menu, and it holds for the day: opening a dish
// and coming back, or closing the application, does not send the guests away. The next day starts with the
// owner alone again, as every day does.
//
// It is kept on the phone and nowhere else. The server is told who eats each time it is asked for a menu.

const KEY = "goodfood.table";

interface Table {
  /** The day this was said, as the phone counts days: 2026-12-31. */
  day: string;
  /** The guests who eat, by id. */
  guests: string[];
  /** The guests here just for today who were already seated once, so that switching one off is not undone. */
  met: string[];
}

const today = () => new Intl.DateTimeFormat("sv-SE").format(new Date());

function read(): Table {
  const nobody = { day: today(), guests: [], met: [] };
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? "null") as Partial<Table> | null;
    if (kept?.day !== nobody.day || !Array.isArray(kept.guests) || !Array.isArray(kept.met)) return nobody;
    return { day: kept.day, guests: kept.guests.map(String), met: kept.met.map(String) };
  } catch {
    return nobody;
  }
}

function write(table: Table) {
  try {
    localStorage.setItem(KEY, JSON.stringify(table));
  } catch {
    // A browser that keeps nothing still has its menu: the guests are then said again after each visit.
  }
}

/** The guests said to eat today. Nobody, when nothing was said today. */
export function seated(): string[] {
  return read().guests;
}

/** Say who eats today, and keep it for the day. It answers with what it kept. */
export function seat(guests: string[]): string[] {
  write({ ...read(), guests });
  return guests;
}

/**
 * Seat the guests who are here just for today and have not been seated yet. Somebody listed because they
 * eat today starts at the table; once the cook has switched them off, they stay off. It answers with whoever
 * it has just seated.
 */
export function welcome(here: string[]): string[] {
  const table = read();
  const arrived = here.filter((guest) => !table.met.includes(guest));
  if (arrived.length === 0) return [];
  write({ ...table, guests: [...new Set([...table.guests, ...arrived])], met: [...table.met, ...arrived] });
  return arrived;
}
