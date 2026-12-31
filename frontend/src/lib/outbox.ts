// What the phone keeps for when it cannot reach home: the last shopping list it was given, what the owner said
// about it that the server has not heard yet, and who was signed in. A shop is where the list is needed most
// and where the connection is worst, so ticking works without one and is sent when there is a way through.

import { ask, fetchShopping, Refused, type Account, type Shopping, type Unsent } from "./api";

const UNSENT = "goodfood.outbox";
const LIST = "goodfood.shopping";
const ACCOUNT = "goodfood.account";

/** Read something kept, or nothing if the browser will not say or it does not parse. */
function kept<Thing>(key: string): Thing | undefined {
  try {
    const text = localStorage.getItem(key);
    return text ? (JSON.parse(text) as Thing) : undefined;
  } catch {
    return undefined;
  }
}

/** Keep something. A browser that refuses to store is a browser that works only while it is connected. */
function keep(key: string, thing: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(thing));
  } catch {
    // nothing to do about it
  }
}

const listeners = new Set<() => void>();
let unsent: Unsent[] | undefined;

/** What the server has not heard yet, oldest first. The same array until it changes, so a screen can watch it. */
export function waiting(): Unsent[] {
  unsent ??= kept<Unsent[]>(UNSENT) ?? [];
  return unsent;
}

function setWaiting(next: Unsent[]): void {
  unsent = next;
  keep(UNSENT, next);
  for (const listener of listeners) listener();
}

/** Be told whenever what is waiting changes. Returns how to stop being told. */
export function watch(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

let sending: Promise<void> | undefined;

/** Send what is waiting, oldest first, and stop at the first thing that finds no way through. */
export function flush(): Promise<void> {
  sending ??= (async () => {
    try {
      for (let next = waiting()[0]; next; next = waiting()[0]) {
        try {
          await ask(next.path, next.body, next.method);
        } catch (error) {
          // No way through, or signed out: it waits. Any other refusal is the server's last word on it, and
          // sending it again would get the same answer, so it is let go.
          if (!(error instanceof Refused) || error.status === 401) return;
        }
        setWaiting(waiting().slice(1));
      }
    } finally {
      sending = undefined;
    }
  })();
  return sending;
}

/**
 * Say something about the list. True when the server heard it; false when it is kept to be said later. When
 * the server refuses, that is thrown: it will not change its mind.
 */
export async function say(change: Unsent): Promise<boolean> {
  if (waiting().length === 0) {
    try {
      await ask(change.path, change.body, change.method);
      return true;
    } catch (error) {
      if (error instanceof Refused) throw error;
    }
  }
  setWaiting([...waiting(), change]);
  return false;
}

/** The list as the server has it, or the last one it gave when it cannot be reached. */
export async function listOrCopy(): Promise<{ list: Shopping; live: boolean }> {
  await flush();
  try {
    const list = await fetchShopping();
    keep(LIST, list);
    return { list, live: true };
  } catch (error) {
    const copy = kept<Shopping>(LIST);
    if (error instanceof Refused || !copy) throw error;
    return { list: copy, live: false };
  }
}

/** The list as the owner left it: what the server said, with what it has not heard yet laid over it. */
export function withUnsent(list: Shopping, changes: Unsent[]): Shopping {
  let { lines, dishes } = list;
  for (const change of changes) {
    const put = change.method === "PUT";
    const food = /\/foods\/([^/]+)\/(bought|refused)$/.exec(change.path);
    const item = /\/items\/([^/]+)(\/bought)?$/.exec(change.path);
    const dish = /\/dishes\/([^/]+)\/refused$/.exec(change.path);
    const shows = change.shows;
    if (food?.[2] === "bought") lines = lines.map((line) => (line.key === food[1] ? { ...line, bought: put } : line));
    else if (food && put) lines = lines.filter((line) => line.key !== food[1]);
    else if (item?.[2]) lines = lines.map((line) => (line.item_id === item[1] ? { ...line, bought: put } : line));
    else if (item) lines = lines.filter((line) => line.item_id !== item[1]);
    else if (shows) lines = [...lines.filter((line) => line.key !== shows.key), shows];
    else if (dish && put) dishes = dishes.filter((one) => one.id !== dish[1]);
  }
  return { ...list, lines, dishes };
}

/** Remember who is signed in, so the door opens in a shop with no connection. */
export function keepAccount(account: Account): void {
  keep(ACCOUNT, account);
}

export function lastAccount(): Account | undefined {
  return kept<Account>(ACCOUNT);
}

/** Signing out leaves nothing of the owner's on the phone. */
export function forget(): void {
  for (const key of [UNSENT, LIST, ACCOUNT]) {
    try {
      localStorage.removeItem(key);
    } catch {
      // nothing was kept
    }
  }
  unsent = [];
  for (const listener of listeners) listener();
}

/** A name for a new line, made on the phone so the line can be sent twice and written once. */
export function newId(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  // An address without HTTPS has no randomUUID; the same randomness, laid out as a version 4 UUID.
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = ((bytes[6] ?? 0) & 0x0f) | 0x40;
  bytes[8] = ((bytes[8] ?? 0) & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}
