// The shapes the backend returns (backend/src/goodfood/carta.py). Written by hand while the API is one
// endpoint; they will be generated from its OpenAPI schema when it grows.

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
  sample: boolean;
}

export async function fetchCarta(guestEats: boolean): Promise<Carta> {
  const answer = await fetch(`/api/v1/carta?guest=${guestEats}`, { headers: { Accept: "application/json" } });
  if (!answer.ok) throw new Error(`carta: ${answer.status}`);
  return (await answer.json()) as Carta;
}
