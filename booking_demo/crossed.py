"""Crossed keys: Aito adds evidence column by column, so an effect that depends on two columns at once needs them as one value
(a venue type suits one kind of event; an association minds the price more; an extra is wanted by one kind of event).
The same idea as the experiments' `signal_arm` (ADR 0064)."""


def crossed_accept(event_kind: str, venue_type: str, venue_id: str, buyer_type: str, price_ratio: str, lead: str) -> dict:
    return {"kind_type": f"{event_kind}|{venue_type}", "kind_venue": f"{event_kind}|{venue_id}",
            "buyer_price": f"{buyer_type}|{price_ratio}", "lead_type": f"{lead}|{venue_type}"}


def crossed_extra(extra: str, event_kind: str, buyer_type: str, size: str, origin: str, venue_type: str, weather: str, lead: str) -> dict:
    return {"x_kind": f"{extra}|{event_kind}", "x_buyer": f"{extra}|{buyer_type}", "x_size": f"{extra}|{size}", "x_origin": f"{extra}|{origin}",
            "x_type": f"{extra}|{venue_type}", "x_weather": f"{extra}|{weather}", "x_lead": f"{extra}|{lead}"}
