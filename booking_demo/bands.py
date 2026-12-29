"""Number bands: Aito conditions on these strings, the real numbers stay in the venues and requests (ADR 0066)."""

SIZE_EDGES = [(10, "<10"), (25, "10-24"), (50, "25-49"), (100, "50-99"), (200, "100-199")]
LEAD_EDGES = [(30, "<30"), (60, "30-59"), (120, "60-119")]
PRICE_VS_BUDGET_EDGES = [(0.8, "under 80%"), (1.0, "80-99%"), (1.2, "100-119%")]
FILL_EDGES = [(0.3, "<30%"), (0.6, "30-59%"), (0.85, "60-84%")]
PRICE_EDGES = [(80, "<80"), (140, "80-139"), (220, "140-219")]
CAPACITY_EDGES = [(80, "<80"), (200, "80-199"), (500, "200-499")]


def band(value: float, edges: list[tuple[float, str]], top: str) -> str:
    for upper, label in edges:
        if value < upper:
            return label
    return top


def size_band(size: int) -> str:
    return band(size, SIZE_EDGES, "200+")


def lead_band(days: int) -> str:
    return band(days, LEAD_EDGES, "120+")


def price_vs_budget(price: int, budget: int) -> str:
    return band(price / budget, PRICE_VS_BUDGET_EDGES, "over 120%")


def fill_band(size: int, capacity: int) -> str:
    return band(size / capacity, FILL_EDGES, "85%+")


def price_band(price: int) -> str:
    return band(price, PRICE_EDGES, "220+")


def capacity_band(capacity: int) -> str:
    return band(capacity, CAPACITY_EDGES, "500+")
