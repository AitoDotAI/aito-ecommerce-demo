export type Personalisation = "history" | "history-pets" | "pets";

const CHOICES: Personalisation[] = ["history", "history-pets", "pets"];

/** "Picked for you" and the Shop's search ask with the household's pets, not the customer's identity. With the identity in
 *  the query `_recommend` gave figures of 60 % and over that were bought 15 % of the time, and ranked worse than the
 *  product's plain purchase rate (Brier 0.215, AUC 0.546 against 0.152 / 0.632). What the page asks by default (pets and the
 *  last order, without the month) was not measured as such; the nearest measured is pets, month and last order: Brier 0.156,
 *  AUC 0.620, no better than the product's own purchase rate. It is clearly better than identity, and that is the reason
 *  (held-out check, docs/notes/recommend-calibration-results-2026-12-30.md). Engine tickets: td-20261014203906606327 and
 *  td-20261025121311386579; the identity choices can become the default again after the same held-out check. */
export const DEFAULT_PERSONALISATION: Personalisation = "pets";

export function parsePersonalisation(param: string): Personalisation {
  return (CHOICES as string[]).includes(param) ? (param as Personalisation) : DEFAULT_PERSONALISATION;
}

/** The API's query: `identity` puts the customer in the query, `trust` drops the pets filter (src/shop_grid.py). */
export function personalisationQuery(choice: Personalisation): string {
  if (choice === "pets") return "";
  return `&identity=1${choice === "history" ? "&trust=1" : ""}`;
}
