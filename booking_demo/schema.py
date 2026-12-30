"""Aito schemas for the booking world (ADR 0066). Load order = dict order: link targets first."""

S = {"type": "String", "nullable": False}

SCHEMAS: dict[str, dict] = {
    "venues": {"type": "table", "columns": {
        "venue_id": S, "name": {"type": "String", "nullable": False}, "city": S, "country": S, "type": S,
        "capacity_max": {"type": "Int", "nullable": False}, "price_per_head": {"type": "Int", "nullable": False},
        "outdoor": {"type": "Boolean", "nullable": False}, "rating": {"type": "Decimal", "nullable": False},
        "is_new": {"type": "Boolean", "nullable": False}, "price_band": S, "capacity_band": S}},
    "extras": {"type": "table", "columns": {"extra_id": S}},
    "proposals": {"type": "table", "columns": {
        "proposal_id": S, "request_id": S, "venue": {**S, "link": "venues.venue_id"}, "buyer_type": S, "event_kind": S,
        "group_size": {"type": "Int", "nullable": False}, "city": S, "month": S, "weather": S, "origin": S, "size_band": S,
        "lead_band": S, "price_vs_budget": S, "fill_band": S, "outdoor_weather": S,
        "accepted": {"type": "Boolean", "nullable": False}, "venue_type": S, "kind_type": S, "kind_venue": S, "buyer_price": S, "lead_type": S}},
    "proposal_extras": {"type": "table", "columns": {
        "proposal_id": {**S, "link": "proposals.proposal_id"}, "extra": {**S, "link": "extras.extra_id"}, "event_kind": S,
        "buyer_type": S, "size_band": S, "origin": S, "venue_type": S, "outdoor_weather": S, "lead_band": S,
        "x_kind": S, "x_buyer": S, "x_size": S, "x_origin": S, "x_type": S, "x_weather": S, "x_lead": S,
        "added": {"type": "Boolean", "nullable": False}}},
}
