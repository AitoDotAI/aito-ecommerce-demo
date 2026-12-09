export type Personalisation = "history" | "history-pets" | "pets";

const CHOICES: Personalisation[] = ["history", "history-pets", "pets"];

/** "Picked for you" keeps the household's pets filter unless the URL says otherwise: with the customer in the
 *  query and no pets filter, a thin pet signal let an aquarium filter pad into a dog household's picks. */
export const DEFAULT_PERSONALISATION: Personalisation = "history-pets";

export function parsePersonalisation(param: string): Personalisation {
  return (CHOICES as string[]).includes(param) ? (param as Personalisation) : DEFAULT_PERSONALISATION;
}

/** The API's query: `identity` puts the customer in the query, `trust` drops the pets filter (src/shop_grid.py). */
export function personalisationQuery(choice: Personalisation): string {
  if (choice === "pets") return "";
  return `&identity=1${choice === "history" ? "&trust=1" : ""}`;
}
