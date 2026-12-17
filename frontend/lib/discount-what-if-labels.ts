// The discount what-if's visitor-facing words (components/product/DiscountWhatIf.tsx).
// Every band's number is Aito's estimate. Where the product was never shown at a band,
// the estimate rests on the shop-wide band lift and the priors alone, so the row says so
// and the view de-emphasises it. Words only: the estimates themselves are unchanged.

export const DISCOUNT_WHAT_IF_SUBTITLE =
  "Discount what-if · Aito's estimate per discount band, from every product's showings · click a row to see how it is worked out";

export interface BandCounts {
  shown: number;
  purchased: number;
}

function assertCounts({ shown, purchased }: BandCounts): void {
  const whole = (n: number) => Number.isInteger(n) && n >= 0;
  if (!whole(shown) || !whole(purchased) || purchased > shown) {
    throw new Error(`discount what-if: impossible counts, ${purchased} bought of ${shown} shown`);
  }
}

/** True when the product has no showings at this band: the number is an estimate with no observed data behind it here. */
export function isUnobserved(row: BandCounts): boolean {
  assertCounts(row);
  return row.shown === 0;
}

/** The "In the data" cell. */
export function inTheData(row: BandCounts): string {
  return isUnobserved(row) ? "estimate only: never shown at this band" : `${row.purchased} bought of ${row.shown} shown`;
}

/** The normaliser factor in the worked-out chain. */
export function normaliserLabel(value: number): string {
  return `${value.toFixed(3)} (overall adjustment)`;
}
