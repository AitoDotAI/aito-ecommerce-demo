"""Lifts as numbers to send to a page and to order by.

A lift multiplies a probability, so 0.0052 and 0.5 are both ordinary: the first says "a word is
missing although its usual partner is there". Three decimals would make 0.0004 a 0, which prints
as "× 0" and has no logarithm.
"""

from __future__ import annotations

import math

SMALL = 0.05   # below this, digits are counted from the first one that isn't 0


def round_lift(lift: float) -> float:
    """Three decimals, or three significant digits for a small lift: 1.3912 → 1.391, 0.00043219 → 0.000432."""
    return float(f"{lift:.3g}") if abs(lift) < SMALL else round(lift, 3)


def impact(lift: float) -> float:
    """How far a lift moves the odds, whichever way: 0.5 as far as 2.0. A lift of 0 moves them furthest of all."""
    return abs(math.log(lift)) if lift > 0 else math.inf


def lift_text(lift: float) -> str:
    """Two decimals, or two significant digits for a small lift: '1.39', '0.0052'."""
    return f"{lift:.2g}" if 0 < lift < SMALL else f"{lift:.2f}"
