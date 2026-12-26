/**
 * Acquisition's decision (docs/notes/decision-per-screen-proposals.md, option (a)): which source to grow, ranked by the customers who STAY (3 or more
 * orders in their first 6 months: the page's "Becomes regular", a Wilson 95 % interval). The shop has no spend data, so the card makes no spend or
 * return claim; a lead is stated only when the top source's interval is clear of the next one's. Null when fewer than two sources can be compared.
 */
import type { AcquisitionSource } from "./types";

export interface AcquisitionDecision { decision: string; impact: string; ranking: string }

const share = (r: { successes: number; total: number }) => r.successes / Math.max(r.total, 1);
const pct = (v: number) => `${Math.round(100 * v)} %`;
const range = (r: { low: number; high: number }) => `${Math.round(100 * r.low)}–${Math.round(100 * r.high)} %`;

/** `label` shows a source the way the page's table does ("organic" → "Organic search"). */
export function acquisitionDecision(sources: AcquisitionSource[], label: (source: string) => string = (s) => s): AcquisitionDecision | null {
  const ranked = sources.filter((s) => s.regular.total > 0).sort((a, b) => share(b.regular) - share(a.regular));
  if (ranked.length < 2) return null;
  const [top, next] = ranked;
  const name = (s: AcquisitionSource) => label(s.source);
  const stayed = (s: AcquisitionSource) =>
    `${pct(share(s.regular))} of its customers stayed (3 or more orders in their first 6 months; 95 % interval ${range(s.regular)}, ${s.regular.total} customers)`;
  const lead = top.regular.low > next.regular.high;
  const converter = [...ranked].sort((a, b) => share(b.conversion) - share(a.conversion))[0];
  const contrast = converter.source !== top.source
    ? ` ${name(converter)} converts the most new visitors (${pct(share(converter.conversion))}), but ${pct(share(converter.regular))} of its customers stayed.`
    : "";
  return {
    decision: lead ? `${name(top)} brings the customers who stay` : "No source clearly keeps more of its customers",
    impact: lead
      ? `${name(top)}: ${stayed(top)}.${contrast}`
      : `${name(top)} and ${name(next)} keep about as many of their customers (their intervals overlap): ${name(top)} ${range(top.regular)}, ${name(next)} ${range(next.regular)}.${contrast}`,
    ranking: `Ranked by customers who stay: ${ranked.map(name).join(" · ")}`,
  };
}
