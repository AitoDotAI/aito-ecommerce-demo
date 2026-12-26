// The discount what-if's visitor-facing words (components/product/DiscountWhatIf.tsx).
// Every band's number is Aito's estimate. Where the product was never shown at a band,
// the estimate rests on the shop-wide band lift and the priors alone, so the row says so
// and the view de-emphasises it. Words only: the estimates themselves are unchanged.

import { liftText } from "./lift-text.ts";

export const DISCOUNT_WHAT_IF_SUBTITLE =
  "Discount what-if · Aito's estimate per discount band, from every product's showings · click a row to see how it is worked out";

export interface BandCounts {
  shown: number;
  purchased: number;
}

/** Whole, non-negative counts with no more purchases than showings. */
function countsAreValid({ shown, purchased }: BandCounts): boolean {
  const whole = (n: number) => Number.isInteger(n) && n >= 0;
  return whole(shown) && whole(purchased) && purchased <= shown;
}

/** True when the product has no showings at this band: the number is an estimate with no observed data behind it here. Invalid counts are not "unobserved". */
export function isUnobserved(row: BandCounts): boolean {
  return countsAreValid(row) && row.shown === 0;
}

/** The "In the data" cell. Impossible counts are logged and said, never shown as data, and do not take the Product view down. */
export function inTheData(row: BandCounts): string {
  if (!countsAreValid(row)) {
    console.error(`discount what-if: impossible counts, ${row.purchased} bought of ${row.shown} shown`);
    return "counts unavailable";
  }
  return row.shown === 0 ? "estimate only: never shown at this band" : `${row.purchased} bought of ${row.shown} shown`;
}

/** The normaliser factor in the worked-out chain. */
export function normaliserLabel(value: number): string {
  return `${liftText(value, 3)} (overall adjustment)`;
}
