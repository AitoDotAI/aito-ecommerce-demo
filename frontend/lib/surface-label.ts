/**
 * A session surface's name where it is shown with a purchase rate (the Product view's "By surface").
 *
 * "landing" is not customers' landing visits: it is the visits of visitors who never buy (ADR 0040, F2's denominator; the generator draws them
 * with can_buy false by construction), so its 0 % is the definition. Named for what it is, it does not read as "landing visitors never buy"
 * (board ticket td-20261204110525676620). Every other surface is its name in words ("bought_together" -> "bought together").
 */
export const surfaceLabel = (s: string): string => (s === "landing" ? "never-buy visitors (bounces)" : s.replace(/[-_]/g, " "));
