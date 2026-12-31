// The shapes the backend returns and the calls the screens make. Written by hand while they are few; they
// will be generated from the API's OpenAPI schema when they stop being so.

export type ReasonKind = "good" | "food" | "plain";
export type Level = "none" | "low" | "some" | "plenty";
export type Place = "fridge" | "freezer" | "pantry";

export interface Dish {
  id: string;
  name: string;
  hands_on_min: number;
  total_min: number | null;
  reason: string;
  reason_kind: ReasonKind;
  /** How much of the dish is already at home, from 0 to 1. */
  have: number;
  soon: boolean;
  /** A dish without meat or fish, as written or in its vegetarian version. */
  vegetarian: boolean;
  /** What is not at home, by name. */
  missing: string[];
  /** Whether it could be cooked vegetarian for two with what is at home. */
  guest_ready: boolean;
}

/** A guest who comes often, as the menu shows them: by name, with a switch for today. */
export interface Seat {
  id: string;
  name: string;
  eats: boolean;
  /** Here just for today: a guest added on the spot, who starts at the table. */
  today: boolean;
}

export type Diet = "vegan" | "vegetarian" | "pescatarian" | "omnivore";
export type Goal = "health" | "maintain" | "lose" | "gain";

/** What can be said about somebody who eats here. */
export interface Profile {
  name: string;
  diet: Diet;
  /** How much they eat, against the portion a recipe is written for. */
  appetite: number;
  goal: Goal;
  allergies: string[];
  /** Foods they would rather not find on the plate, by id. */
  dislikes: string[];
  /** Said of a guest: here just today, or one who comes often. Left unsaid, a known guest stays as they were. */
  just_today?: boolean;
}

export interface Diner extends Profile {
  id: string;
  kind: "owner" | "guest";
  /** The one day a guest added on the spot is here for; nothing for the owner and for a guest who comes often. */
  only_on: string | null;
}

export interface Menu {
  day: string;
  days: number;
  fresh_days: number;
  pantry_days: number;
  /** The guests who come often, and who of them eats today. */
  diners: Seat[];
  /** The meals each dish was weighed for: the owner's, and one for each guest who eats. */
  meals: number;
  season: string[];
  dishes: Dish[];
  /** Whether goodfood has been told anything about this kitchen yet. */
  pantry_known: boolean;
  /** The dish cooked a while ago that nobody has said anything about, when it is worth one more question. */
  ask: { group_id: string; dish_id: string; name: string } | null;
  /** The dishes this kitchen cannot cook, for want of something they need. A short menu may be its doing. */
  left_out: number;
}

export interface Food {
  id: string;
  name: string;
  group: string;
  place: Place;
  keeps: number | null;
  freezes: number | null;
  staple: boolean;
  /** Where the catalogue keeps it, when this household keeps it somewhere else. */
  usual: Place | null;
}

export interface Belief {
  amount: number;
  level: Level;
  place: Place;
  days_left: number | null;
  /** The day goodfood stopped counting on it because its time ran out with no news. */
  lapsed: string | null;
}

export interface Item {
  food: Food;
  belief: Belief;
  sureness: "sure" | "likely" | "doubtful";
  /** Whether it is worth using soon. */
  hurry: boolean;
}

/** What came of telling goodfood something: the group to take back, and the food as it now stands. */
export interface Change {
  group_id: string;
  item: Item;
}

export interface Line {
  food_id: string;
  text: string;
  /** All of it is at home, part of it, none, something that stands in for it, or nobody keeps count. */
  have: "all" | "some" | "none" | "instead" | "uncounted";
  optional: boolean;
  check_label: boolean;
  /** What to use in its place and what to do differently, when something at home stands in for it. */
  instead: string | null;
}

export interface Stage {
  text: string;
  /** How to set the oven for this step, when it uses it. */
  oven: string | null;
}

export interface Page {
  id: string;
  name: string;
  vegetarian: boolean;
  /** What the dish's other version is called, when it has one. */
  other: string | null;
  /** The meals it is scaled to: one for each of those who eat, each at their own size. */
  portions: number;
  /** What that comes to when somebody does not eat a plain portion: "Cuento para ti ración y media". */
  sized: string | null;
  hands_on_min: number;
  total_min: number;
  needs: string[];
  ingredients: Line[];
  steps: Stage[];
  technique: string | null;
  cooked_here: boolean;
  /** What the cook said the last time they made it, for this time. */
  last_time: string | null;
}

/** The server said no, and with which status: 401 is "sign in first", 429 "wait a while". */
export class Refused extends Error {
  constructor(
    readonly path: string,
    readonly status: number,
  ) {
    super(`${path}: ${status}`);
  }
}

const ACCOUNT = "/api/v1/account";
let whenSignedOut = () => {};

/** What to do when the server stops recognising the session in the middle of things. */
export function onSignedOut(act: () => void) {
  whenSignedOut = act;
}

/** Ask the server. It throws `Refused` when the server says no, and whatever `fetch` throws when it cannot be reached. */
export async function ask<Answer>(path: string, body?: unknown, method?: string): Promise<Answer> {
  const sending = body !== undefined;
  const answer = await fetch(path, {
    method: method ?? (sending ? "POST" : "GET"),
    headers: sending ? { Accept: "application/json", "Content-Type": "application/json" } : { Accept: "application/json" },
    body: sending ? JSON.stringify(body) : undefined,
  });
  if (answer.status === 401 && !path.startsWith(ACCOUNT)) whenSignedOut();
  if (!answer.ok) throw new Refused(path, answer.status);
  return (answer.status === 204 ? undefined : await answer.json()) as Answer;
}

/** Whether this goodfood has an owner yet, and whether this browser is signed in as them. */
export interface Account {
  claimed: boolean;
  signed_in: boolean;
  name: string | null;
}

export const fetchAccount = () => ask<Account>(ACCOUNT);

export const claimAccount = (name: string, password: string) => ask<Account>(`${ACCOUNT}/claim`, { name, password });

export const signIn = (password: string) => ask<Account>(`${ACCOUNT}/session`, { password });

export const signOut = () => ask<void>(`${ACCOUNT}/session`, undefined, "DELETE");

/** `guests=a&guests=b`, as the server reads a list of the guests who eat. */
const named = (guests: string[]) => guests.map((guest) => `guests=${encodeURIComponent(guest)}`).join("&");

/** The menu for the owner and the guests who eat today. */
export const fetchMenu = (guests: string[]) => ask<Menu>(`/api/v1/menu?${named(guests)}`);

export const fetchDiners = () => ask<Diner[]>("/api/v1/diners");

export const addDiner = (profile: Profile) => ask<Diner>("/api/v1/diners", profile);

export const changeDiner = (id: string, profile: Profile) => ask<Diner>(`/api/v1/diners/${id}`, profile, "PUT");

export const removeDiner = (id: string) => ask<void>(`/api/v1/diners/${id}`, undefined, "DELETE");

export const fetchPantry = () => ask<Item[]>("/api/v1/pantry");

/** The whole catalogue, or the foods whose name has the text. */
export const fetchFoods = (text?: string) =>
  ask<Food[]>(text ? `/api/v1/foods?q=${encodeURIComponent(text)}` : "/api/v1/foods");

/**
 * How this household cooks and shops: how many portions at a time, how many days of menu a trip is for, and
 * what the kitchen has of what a recipe may ask for.
 */
export interface Kitchen {
  portions: number;
  horizon: number;
  equipment: string[];
}

export const fetchKitchen = () => ask<Kitchen>("/api/v1/kitchen");

/** How the backups are: when the last one was written, how many are kept, and whether a night went by without one. */
export interface Backups {
  on: boolean;
  latest: { file: string; at: string; bytes: number } | null;
  count: number;
  /** A night went by without a backup, or the last attempt failed. */
  late: boolean;
  /** Whose key they are sealed with: goodfood's own, kept beside them, or a passphrase the operator set. */
  key: "own" | "passphrase";
  /** The local hour after which the night's backup is written. */
  hour: number;
}

export const fetchBackups = () => ask<Backups>("/api/v1/backups");

/** The notices goodfood sends, at most one a day: whether they are on, and the last one. */
export interface Notices {
  /** Whether the server was told where to send them. Without that it sends none. */
  on: boolean;
  /** The local hour after which it looks, once a day, whether there is something worth saying. */
  hour: number;
  last: { day: string; message: string; sent: boolean } | null;
}

export const fetchNotices = () => ask<Notices>("/api/v1/notices");

/** Send a notice now, to see it arrive. */
export const tryNotice = () => ask<{ sent: boolean }>("/api/v1/notices/test", {});

/** Say one thing or several. What is not said stays as it was; the equipment is said whole. */
export const tellKitchen = (said: Partial<Kitchen>) => ask<Kitchen>("/api/v1/kitchen", said, "PUT");

/** Say where this household keeps a food. */
export const keepFood = (foodId: string, place: Place) => ask<Food>(`/api/v1/foods/${foodId}/place`, { place }, "PUT");

export const tellSeen = (foodId: string, level: Level) => ask<Change>(`/api/v1/pantry/${foodId}/seen`, { level });

export const tellBought = (foodId: string) => ask<Change>(`/api/v1/pantry/${foodId}/bought`, {});

export const tellMoved = (foodId: string, place: Place) => ask<Change>(`/api/v1/pantry/${foodId}/moved`, { place });

/** A walk through the kitchen, told in one go. */
export const tellReview = (seen: { food_id: string; level: Level }[]) =>
  ask<{ group_id: string; count: number }>("/api/v1/pantry/review", { seen });

export const takeBack = (groupId: string) => ask<void>(`/api/v1/events/${groupId}/undo`, {});

/** A dish for the owner and the guests who eat. Without a number of meals, one for each of them. */
export const fetchDish = (id: string, vegetarian: boolean, portions: number | undefined, guests: string[]) =>
  ask<Page>(
    `/api/v1/dishes/${id}?vegetarian=${vegetarian}${portions ? `&portions=${portions}` : ""}${guests.length ? `&${named(guests)}` : ""}`,
  );

/** How a dish turned out, as the cook says it. */
export type Liking = "again" | "fine" | "no";
/** What to remember the next time: it took longer, it wanted longer in the oven, it came out short, there was too much. */
export type Remark = "longer" | "underdone" | "little" | "plenty";

/** A cooking: the note to take back if it was a slip, and what may be said of it. */
export interface Made {
  group_id: string;
  /** What the dish took that goodfood still counts on, the scarcest first: has any of it run out? */
  used: { food_id: string; name: string; left: Level }[];
  /** What may be remembered of this dish for the next time. */
  remarks: Remark[];
}

export const tellCooked = (id: string, vegetarian: boolean, portions: number, guests: string[]) =>
  ask<Made>(`/api/v1/dishes/${id}/cooked`, { vegetarian, portions, guests });

/** Say how a cooked dish turned out, what to remember the next time, or that you would rather not say. */
export const tellVerdict = (groupId: string, told: { liking?: Liking; remarks?: Remark[]; passed?: boolean }) =>
  ask<{ group_id: string; liking: Liking | null; remarks: Remark[] }>(`/api/v1/verdicts/${groupId}`, told, "PUT");

// The week.

/** One meal the week knows of. */
export interface Meal {
  /** What to name to take it back, when it was written down by hand. Null for a dish that was cooked. */
  id: string | null;
  /** The group of events to take back for a dish that was cooked. Null for a meal written down by hand. */
  group_id: string | null;
  day: string;
  name: string;
  /** Eaten away from the pantry, or cooked by somebody else. */
  outside: boolean;
  /** Whether goodfood knows what it held. A meal known only by its name counts for nothing. */
  known: boolean;
  /** What the cook said of a dish they cooked. Null until they say, and for a meal eaten out. */
  liking: Liking | null;
}

/** One thing the week reads, against its yardstick. */
export interface Gauge {
  key: "protein" | "legumes" | "fish" | "vegetables" | "variety" | "meat";
  title: string;
  count: number;
  of: number;
  at_most: boolean;
  says: string;
  /** Where the yardstick comes from. */
  basis: string;
  standing: "established" | "estimated" | "disputed";
  leads: boolean;
  /** One mark for each thing counted: 1 when the meal got there or the serving is there. A ceiling has none. */
  marks: number[];
}

export interface Week {
  day: string;
  since: string;
  /** The owner, whose week this is, and what they are after. */
  owner_id: string;
  goal: Goal;
  says: string;
  meals: Meal[];
  gauges: Gauge[];
}

/** Something that can be written down as eaten: an everyday plate, or one of goodfood's own dishes. */
export interface Found {
  kind: "plate" | "dish";
  id: string;
  name: string;
  vegetarian: boolean;
}

export const fetchWeek = () => ask<Week>("/api/v1/week");

export const findPlates = (text: string) => ask<Found[]>(`/api/v1/week/plates?q=${encodeURIComponent(text)}`);

/** Write down a meal eaten away from the pantry. */
export const tellAte = (said: { plate?: string; dish?: string; vegetarian?: boolean; text?: string; days_ago: number }) =>
  ask<{ id: string }>("/api/v1/week/meals", said);

export const forgetMeal = (id: string) => ask<void>(`/api/v1/week/meals/${id}`, undefined, "DELETE");

// The shopping list.

export type Shop = "greengrocer" | "supermarket" | "other";

/** One line of the shopping list. */
export interface ShopLine {
  /** The food's id, or "own:" and the id of the owner's own line when it is not a food. */
  key: string;
  food: Food | null;
  name: string;
  amount: number | null;
  /** How much to bring, as the list says it: "3 latas", "800 g". */
  reads: string;
  shop: Shop;
  why: "dish" | "restock" | "guest" | "own";
  /** Said under the name when it is not a dish that asks for it: "Queda poco". */
  reason: string;
  /** The dishes that ask for it, by name. */
  dishes: string[];
  bought: boolean;
  item_id: string | null;
}

/** A dish the list is made for, and what it lacks. */
export interface Planned {
  id: string;
  name: string;
  /** Minutes of hands-on work, and how much of the dish is already at home, from 0 to 1. */
  hands_on_min: number;
  have: number;
  lacks: string[];
  /** What it lacks, as a sentence: "Faltan salmón y espinacas". */
  says: string;
}

export interface Shopping {
  day: string;
  days: number;
  fresh_days: number;
  /** Days of menu the home would hold with the list bought. */
  days_after: number;
  /** Whether a trip is worth making now, and what goodfood says about it: in full, and in two words. */
  worth: boolean;
  says: string;
  call: string;
  dishes: Planned[];
  lines: ShopLine[];
  pantry_known: boolean;
}

export const fetchShopping = () => ask<Shopping>("/api/v1/shopping");

/**
 * Something said about the list, as it travels to the server. Every one can be sent twice without harm, so
 * the page keeps those it could not send and sends them again when it finds a way through (see outbox.ts).
 */
export interface Unsent {
  method: "PUT" | "DELETE" | "POST";
  path: string;
  body?: unknown;
  /** A line the owner added, as the page shows it until the server has heard of it. Never sent. */
  shows?: ShopLine;
}

const LIST = "/api/v1/shopping";

export const list = {
  tick: (foodId: string, amount: number | null): Unsent => ({
    method: "PUT",
    path: `${LIST}/foods/${foodId}/bought`,
    body: amount ? { amount } : {},
  }),
  untick: (foodId: string): Unsent => ({ method: "DELETE", path: `${LIST}/foods/${foodId}/bought` }),
  tickItem: (itemId: string): Unsent => ({ method: "PUT", path: `${LIST}/items/${itemId}/bought` }),
  untickItem: (itemId: string): Unsent => ({ method: "DELETE", path: `${LIST}/items/${itemId}/bought` }),
  add: (line: { id: string; food_id?: string; text?: string }, shows: ShopLine): Unsent => ({
    method: "POST",
    path: `${LIST}/items`,
    body: line,
    shows,
  }),
  remove: (itemId: string): Unsent => ({ method: "DELETE", path: `${LIST}/items/${itemId}` }),
  refuseFood: (foodId: string): Unsent => ({ method: "PUT", path: `${LIST}/foods/${foodId}/refused` }),
  acceptFood: (foodId: string): Unsent => ({ method: "DELETE", path: `${LIST}/foods/${foodId}/refused` }),
  refuseDish: (dishId: string): Unsent => ({ method: "PUT", path: `${LIST}/dishes/${dishId}/refused` }),
  acceptDish: (dishId: string): Unsent => ({ method: "DELETE", path: `${LIST}/dishes/${dishId}/refused` }),
};
