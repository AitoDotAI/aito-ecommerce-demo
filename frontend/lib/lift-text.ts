/** A lift as text. No imports, so it is tested without a browser. */

/** Below this a lift is shown with two significant digits: "0.0052", never "0.0". */
const SMALL = 0.05;
/** Below this a lift is as good as 0 on a bar chart: it fills its bar and does not set the scale. */
const OFF_SCALE = 0.001;

export function liftText(lift: number, decimals: number): string {
  if (!(lift > 0 && lift < SMALL)) return lift.toFixed(decimals);
  return lift.toFixed(Math.min(100, 1 - Math.floor(Math.log10(lift))));
}

/** The factors of a probability as the reader sees them, and what is missing from their product: Aito's
 *  normalising constant. It is worked out from the shown numbers, so multiplying those gives the shown result. */
export function shownChain(base: number, lifts: number[], final: number | null): { lifts: string[]; normalizer: number } {
  const shown = lifts.map((lift) => liftText(lift, 1));
  const product = shown.reduce((sum, lift) => sum * Number(lift), Math.round(base * 100) / 100);
  return { lifts: shown, normalizer: final !== null && product > 0 ? final / product : 1 };
}

/** How far a lift moves the odds, whichever way: 0.5 as far as 2. A lift of 0 moves them furthest; a finite number, so it sorts. */
export function liftSize(lift: number): number {
  return lift > 0 ? Math.abs(Math.log(lift)) : Number.MAX_VALUE;
}

/** How far a lift reaches on a bar, 0 to 1, when `reach` is the furthest lift shown; a lift of 0 fills it. */
export function barShare(lift: number, reach: number): number {
  return Math.min(1, liftSize(lift) / Math.log(reach));
}

/** The scale of the bars: the furthest lift either way, at least 1.5. A lift that is 0, or as good as 0, is left out. */
export function barReach(lifts: number[]): number {
  return Math.max(1.5, ...lifts.filter((lift) => lift >= OFF_SCALE).map((lift) => Math.max(lift, 1 / lift)));
}
