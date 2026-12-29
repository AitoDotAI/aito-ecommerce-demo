"""The booking page's service (booking_demo/service.py), with a fake Aito that answers by query shape."""

from booking_demo.service import MIN_SUPPORT, extras_for, venues_for

REQUEST = {"buyer_type": "corporate", "event_kind": "conference", "group_size": 100, "city": "Bangalore", "month": 10,
           "lead_days": 90, "budget_per_head": 120, "origin": "domestic"}
VENUES = [
    {"venue_id": "v001", "name": "Alder House Bangalore", "type": "city_hotel", "price_per_head": 100, "capacity_max": 300, "capacity_band": "200-499", "outdoor": False},
    {"venue_id": "v002", "name": "Brindle Court Bangalore", "type": "heritage_palace", "price_per_head": 160, "capacity_max": 200, "capacity_band": "200-499", "outdoor": True},
    {"venue_id": "v003", "name": "Calloway Retreat Bangalore", "type": "resort", "price_per_head": 150, "capacity_max": 250, "capacity_band": "200-499", "outdoor": True},
]


class FakeAito:
    """P by venue id; the support of the id form per venue, and of the properties form for everyone."""
    def __init__(self, p_by_venue, id_support, props_support=500):
        self.p, self.id_support, self.props_support, self.sent = p_by_venue, id_support, props_support, []

    def batch(self, queries):
        self.sent.append(queries)
        return [self._one(q) for q in queries]

    def _one(self, q):
        if q["from"] == "venues":
            return {"hits": VENUES} if "capacity_max" in q["where"] else {"total": 8}
        if "predict" not in q:   # a count of similar rows
            venue = q["where"].get("venue")
            return {"total": self.id_support.get(venue, 0) if venue else self.props_support}
        venue = q["where"].get("venue", q["where"].get("venue.type"))
        p = self.p.get(venue, 0.2)
        return {"hits": [{"feature": False, "$p": 1 - p}, {"feature": True, "$p": p}]}


def test_venues_are_ranked_by_the_chance_that_the_proposal_is_accepted_and_say_which_form_answered():
    aito = FakeAito({"v001": 0.4, "v003": 0.1, "heritage_palace": 0.3}, {"v001": 200, "v002": 5, "v003": 80})

    out = venues_for(aito, REQUEST)

    assert [a["venue_id"] for a in out["ranked"]] == ["v001", "v002", "v003"]
    assert [a["form"] for a in out["ranked"]] == ["id", "properties", "id"]   # v002 has 5 proposals: asked by its properties
    assert out["fit"] == 3 and out["in_city"] == 8


def test_a_venue_whose_answer_rests_on_too_little_goes_to_not_enough_history_not_into_the_ranking():
    aito = FakeAito({"v001": 0.4}, {"v001": 200}, props_support=MIN_SUPPORT - 1)

    out = venues_for(aito, REQUEST)

    assert [a["venue_id"] for a in out["ranked"]] == ["v001"]
    assert {t["venue_id"] for t in out["not_enough_history"]} == {"v002", "v003"}


def test_the_capacity_filter_is_asked_with_the_real_group_size():
    aito = FakeAito({}, {})

    venues_for(aito, {**REQUEST, "group_size": 101})

    assert aito.sent[0][0]["where"]["capacity_max"] == {"$gte": 101}


def test_extras_are_listed_strongest_first_and_the_unsupported_ones_apart():
    aito = FakeAito({}, {}, props_support=0)
    # extras are asked by extra id, not by venue: support comes from the count query with no venue field
    out = extras_for(aito, REQUEST, VENUES[0])

    assert out["extras"] == [] and len(out["not_enough_history"]) == 10
