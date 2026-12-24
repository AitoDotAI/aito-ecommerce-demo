/** The KPI dashboard's types and wording (ADR 0065). The API is /api/kpi/v1 (src/kpi_routes.py); every answer says its kind. */

export type Kpi = "revenue" | "margin" | "orders" | "aov" | "churn";
export type Kind = "counted" | "arithmetic" | "aito";

export const KPI_LABEL: Record<Kpi, string> = {
  revenue: "Revenue", margin: "Margin", orders: "Orders", aov: "Average order", churn: "Churn",
};

export interface Point { month: string; value: number; n?: number }
export interface Segment { field: string; value: string }

export interface Choices { kpis: Kpi[]; segments: Record<string, string[]> }
export interface Series { kpi: Kpi; kind: Kind; points: Point[] }

/** A block the API could not answer carries its reason; the page shows it in words. */
export interface Unavailable { available: false; kind: Kind; reason: string }

export interface WhyMoved {
  available: true; kind: Kind; month: string; previous_month: string; this_month: number; previous: number; change: number;
  by: Record<string, { value: string; this_month: number; previous_month: number; change: number }[]>;
  values: Record<string, number>; unusual: Unavailable | { available: true }; evidence: string;
}
export interface Drivers {
  available: true; kind: Kind; evidence: string; fields_without_effect: string[];
  drivers: { field: string; value: string; lift: number; churn_rate: number; churn_rate_overall: number; n: number; enough: boolean }[];
}
export interface SeasonalForecast {
  available: true; kind: "arithmetic"; method_note: string; last_month: string; errors_replayed: number;
  months: { month: string; point: number; low: number; high: number }[];
  p_next_above_this_month: number | null; p_basis?: string; enough: boolean;
}
export interface ChurnForecast {
  available: true; kind: "aito"; horizon: string; active_customers: number; expected_to_leave: number; likely_to_leave: number;
  interval: [number, number]; interval_note: string; evidence: string; enough: boolean;
}
export interface Actions {
  available: true; kind: Kind; evidence: string; customers_ranked: number; likely_to_leave: number; enough: boolean;
  actions: { label: string; best_for: number; net_vs_none_eur: number; mean_purchase_lift_p: number }[];
}
export type Answer<T> = T | (Unavailable & Record<string, unknown>);

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

export function monthLabel(month: string): string {
  return `${MONTHS[Number(month.slice(5, 7)) - 1]} ${month.slice(0, 4)}`;
}

function shift(month: string, delta: number): string {
  const i = Number(month.slice(0, 4)) * 12 + Number(month.slice(5, 7)) - 1 + delta;
  return `${Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, "0")}`;
}

/** What a card states: the latest month, the month before and the same month a year earlier ONLY when the series holds exactly those
 *  months (a gap is never bridged), and the last 12 months for the sparkline. */
export function cardFacts(points: Point[]) {
  const sorted = [...points].sort((a, b) => a.month.localeCompare(b.month));
  const latest = sorted.at(-1) ?? null;
  const at = (m: string) => sorted.find((p) => p.month === m) ?? null;
  return {
    latest,
    previous: latest ? at(shift(latest.month, -1)) : null,
    yearAgo: latest ? at(shift(latest.month, -12)) : null,
    last12: sorted.slice(-12),
  };
}

const int = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
const two = new Intl.NumberFormat("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const MINUS = "−";

export function formatKpi(kpi: Kpi, value: number): string {
  if (kpi === "churn") return `${(value * 100).toFixed(1)} %`;
  if (kpi === "orders") return int.format(value);
  if (kpi === "aov") return `€${two.format(value)}`;
  return `${value < 0 ? MINUS : ""}€${int.format(Math.abs(value))}`;
}

/** A change with its sign. Churn is a rate, so its change is in percentage points, not a percentage of a percentage. */
export function changeText(kpi: Kpi, now: number, before: number): string {
  const d = now - before;
  if (Math.abs(d) < 1e-9) return "no change";
  const sign = d > 0 ? "+" : MINUS;
  if (kpi === "churn") return `${sign}${Math.abs(d * 100).toFixed(1)} points`;
  const abs = kpi === "orders" ? int.format(Math.abs(d)) : kpi === "aov" ? `€${two.format(Math.abs(d))}` : `€${int.format(Math.abs(d))}`;
  const pct = before !== 0 ? ` (${sign}${Math.abs((d / before) * 100).toFixed(1)} %)` : "";
  return `${sign}${abs}${pct}`;
}

/** P(next month above this month) in words, with the count it comes from first. Without a basis it is not shown at all; a 0 or 1 from few
 *  replays says it is not a certainty. */
export function probabilityText(p: number | null | undefined, basis: string | undefined): string | null {
  if (p == null || !basis) return null;
  const few = (p === 0 || p === 1) ? ", from few months: not a certainty" : "";
  return `${basis} were above this month (P = ${p.toFixed(2)}${few})`;
}

export function segmentParam(s: Segment | null): string {
  return s ? `${s.field}:${s.value}` : "";
}

export function parseSegment(raw: string): Segment | null {
  const i = raw.indexOf(":");
  return i > 0 ? { field: raw.slice(0, i), value: raw.slice(i + 1) } : null;
}

/** The churn forecast's sentence. The expected leavers (Σp) undercounted 1.07-1.36× in the held-out backtest
 *  (docs/verification/kpi-dashboard.md) and showing it is Antti's call (the verdict's option a); until then only the count more likely to
 *  leave than not is shown (option b), and neither Σp nor its interval reaches the screen. */
export function churnForecastText(f: ChurnForecast): string {
  return `${f.likely_to_leave.toLocaleString("en-GB")} of ${f.active_customers.toLocaleString("en-GB")} active customers are more likely than not to stop ordering in ${f.horizon}`;
}
