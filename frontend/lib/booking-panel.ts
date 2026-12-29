import type { AitoPanelConfig } from "./types";

export function bookingPanel(): AitoPanelConfig {
  return {
    operation: "Booking",
    endpoints: ["_search", "_predict", "_batch"],
    description:
      "Venues that hold the group come from a filter on the real capacity (<code>_search</code>). Each is then asked with a " +
      "<code>_predict</code> of <code>accepted</code> on past proposals, with the request's features and the venue, all in one " +
      "<code>_batch</code>. <code>_recommend</code> is not used: under a condition it ranks venues with much history too low. " +
      "Generated data, fictional venues.",
    query: `{
  "from": "proposals",
  "where": {
    "venue": "v017",
    "event_kind": "conference",
    "size_band": "100-199",
    "weather": "rainy",
    "price_vs_budget": "80-99%"
  },
  "predict": "accepted",
  "select": ["$p", "feature", "$why"]
}`,
    links: [{ label: "Aito: _predict", url: "https://aito.ai/docs/api/v2/", kind: "doc" }],
  };
}
