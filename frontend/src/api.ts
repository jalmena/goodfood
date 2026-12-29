// The shapes the backend returns (backend/src/goodfood/carta.py). Written by hand while the screens use one
// endpoint; they will be generated from the API's OpenAPI schema as more screens arrive.

export type ReasonKind = "good" | "food" | "plain";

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

export interface Carta {
  day: string;
  days: number;
  fresh_days: number;
  pantry_days: number;
  guest: string;
  guest_eats: boolean;
  season: string[];
  dishes: Dish[];
  /** Whether goodfood has been told anything about this kitchen yet. */
  pantry_known: boolean;
}

export async function fetchCarta(guestEats: boolean): Promise<Carta> {
  const answer = await fetch(`/api/v1/carta?guest=${guestEats}`, { headers: { Accept: "application/json" } });
  if (!answer.ok) throw new Error(`carta: ${answer.status}`);
  return (await answer.json()) as Carta;
}
