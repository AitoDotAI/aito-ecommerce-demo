/** One factor of a product's KPI estimate in words (components/product/KpiPanel.tsx). No imports, so it is tested without a browser. */

export const BAND_LABEL: Record<string, string> = {
  "none": "No discount",
  "10-15": "10–15 % off",
  "15-20": "15–20 % off",
  "20+": "20 % or more off",
};
const FIELD: Record<string, string> = {
  brand: "Brand", category: "Category", pet_type: "Pet", discount_band: "Offer", rating_band: "Stars",
  label: "Shop label", age: "Age", stock: "Stock", rival_launched: "Rival launched",
  list_price_index: "List price", image_count: "Pictures", description_quality: "Description", ad_level: "Advertising",
};
/** The field name src/product_kpi.py gives a condition that is no property and value: its value is a whole sentence. */
const SENTENCE = "condition";

/** "dental-treats" → "dental treats", "small_animal" → "small animal". */
export const words = (s: string) => s.replace(/[-_]/g, " ");

export function factorText(factor: { fields: string[]; values: Array<string | number | boolean | null> }): string {
  return factor.fields.map((field, i) => {
    const value = factor.values[i];
    return field === SENTENCE ? String(value) : `${FIELD[field] ?? field}: ${valueText(field, value)}`;
  }).join(" · ");
}

function valueText(field: string, value: string | number | boolean | null): string {
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (field === "discount_band") return BAND_LABEL[String(value)]?.toLowerCase() ?? String(value);
  if (field === "rating_band") return value === "unrated" ? "no stars yet" : `${value} stars`;
  if (field === "list_price_index") return `${(Number(value) * 100).toFixed(0)} % of the first list price`;
  return words(String(value));
}
