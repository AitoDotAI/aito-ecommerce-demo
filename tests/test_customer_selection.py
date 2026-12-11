"""A selection of conditions (ADR 0053, the topic tree): customers who meet all of them, counted from the stored facts."""

import pytest

from src.customer_selection import MIN_GROUP, key_of, members, options, parse, view
from src.customer_selection_data import actions, answers, facts, reviews, summary


def customer(**own) -> dict:
    return {"offer": "mostly", "price": "mixed", "rating": "average ratings", "margin": "high-margin", "status": "active", "pets": ["dog"], "diets": [], "region": "helsinki", "categories": [], "brands": [], "review_topics": [], "review_stars": [], "nps_groups": [], "themes": [],
            "churned": False, "total_spent_eur": 10.0, "net_revenue_eur": 10.0, "gross_profit_eur": 3.0, "gross_profit_12m_eur": 3.0,
            "profit_eur": 3.0, "funnel": [4, 3, 2, 1], "first": None, "months": {}, "nps": [],
            "bought": {"dog": {"categories": [], "brands": [], "products": []}, "cat": {"categories": [], "brands": [], "products": []}}, **own}


def test_a_customer_has_one_value_of_a_shopping_trait_so_two_of_one_is_refused():
    with pytest.raises(ValueError, match="one value of each"):
        parse(["price:mixed", "price:value-leaning"])


def test_pets_can_be_ticked_twice_because_a_customer_can_buy_for_both():
    assert parse(["pets:dog", "pets:cat"]) == [("pets", "cat"), ("pets", "dog")]


def test_a_condition_that_is_not_a_trait_and_a_value_is_refused():
    for bad in ("dog", "colour:red", "offer:"):
        with pytest.raises(ValueError, match="Not a condition"):
            parse([bad])


def test_the_key_is_the_conditions_in_a_fixed_order_and_all_when_there_are_none():
    assert key_of(parse(["pets:dog", "offer:mostly"])) == "offer:mostly+pets:dog"
    assert key_of(parse([])) == "all"


def test_a_selection_is_the_customers_who_meet_every_condition():
    customers = {"A": customer(pets=["dog", "cat"]), "B": customer(pets=["dog"]), "C": customer(price="value-leaning", pets=["cat"])}

    assert members(customers, parse(["pets:dog", "pets:cat"])) == ["A"]
    assert members(customers, parse(["price:mixed", "pets:dog"])) == ["A", "B"]


def test_the_tree_counts_what_a_condition_would_leave_and_a_value_replaces_the_traits_other_value():
    customers = {"A": customer(), "B": customer(price="value-leaning"), "C": customer(price="value-leaning", pets=["cat"])}

    counts = {condition: kpis["customers"] for condition, kpis in options(customers, parse(["price:mixed"])).items()}

    assert counts["price:value-leaning"] == 2, "ticking another price replaces the first: it is counted on its own"
    assert counts["pets:cat"] == 0, "no customer is mixed-price and has a cat"
    assert counts["pets:dog"] == 1


def test_a_selection_under_the_minimum_is_given_its_size_and_nothing_else():
    small = {"customers": {f"C{i}": customer() for i in range(MIN_GROUP - 1)}, "shares": {}}

    result = view(small, parse(["offer:mostly"]), [], [], [], {})

    assert result["too_small"] is True and result["customers"] == MIN_GROUP - 1
    assert set(result) == {"key", "conditions", "customers", "options", "too_small", "min_customers"}


@pytest.fixture(scope="module")
def release():
    return facts(), summary(), actions(), reviews(), answers()


def test_one_condition_says_what_its_segment_says(release):
    facts, summary, actions, reviews, answers = release

    result = view(facts, parse(["offer:mostly"]), actions, reviews, answers, summary)

    stored_segment = next(s for s in summary["by_trait"]["offer"] if s["value"] == "mostly")
    assert result["segment"]["customers"] == stored_segment["customers"]
    assert result["segment"]["profit_per_customer_eur"] == stored_segment["profit_per_customer_eur"]


def test_premium_dog_owners_are_exactly_the_customers_with_both_traits(release):
    facts, summary, actions, reviews, answers = release
    conditions = parse(["price:premium-leaning", "pets:dog"])

    result = view(facts, conditions, actions, reviews, answers, summary)

    expected = [c for c in facts["customers"].values() if c["price"] == "premium-leaning" and "dog" in c["pets"]]
    assert result["customers"] == len(expected) and result["too_small"] is False
    assert result["funnel"]["selected"]["impressions"] == sum(c["funnel"][0] for c in expected)


def test_every_funnel_step_is_no_wider_than_the_one_before(release):
    facts, summary, actions, reviews, answers = release

    for conditions in ([], ["offer:mostly"], ["price:premium-leaning", "pets:dog"]):
        f = view(facts, parse(conditions), actions, reviews, answers, summary)["funnel"]["selected"]
        assert f["impressions"] >= f["clicks"] >= f["carts"] >= f["purchases"], conditions


def test_nothing_ticked_is_the_whole_profiled_customer_base(release):
    facts, summary, actions, reviews, answers = release

    result = view(facts, parse([]), actions, reviews, answers, summary)

    assert result["key"] == "all" and result["customers"] == summary["profiled"]


def test_the_trend_has_a_zero_for_a_month_the_selection_did_not_order_in():
    own = {f"C{i}": customer(months={"2026-01": [1, 10.0, 4.0]}) for i in range(MIN_GROUP)}
    stored = {"customers": own | {"X": customer(price="value-leaning", months={"2026-02": [1, 5.0, 1.0]})},
              "shares": {"cheaper": {cid: 0.1 * (i % 5) + 0.1 for i, cid in enumerate(own | {"X": None})}}, "product_names": {}}

    result = view(stored, parse(["price:mixed"]), [], [], [], {"profiled": 31, "profiled_revenue_eur": 1.0, "profiled_profit_eur": 1.0, "gross_margin": 0.3})

    assert result["trend"]["selected"]["months"] == ["2026-01", "2026-02"]
    assert result["trend"]["selected"]["orders"] == [MIN_GROUP, 0]
    assert result["trend"]["all"]["orders"] == [MIN_GROUP, 1]


def test_the_segment_route_answers_any_combination_and_says_when_it_is_not_one(release):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.customer_profile_routes import router

    app = FastAPI()
    app.include_router(router)
    api = TestClient(app)

    both = api.get("/api/customer-profiles/segment", params=[("c", "pets:dog"), ("c", "price:premium-leaning")]).json()
    assert both["key"] == "pets:dog+price:premium-leaning" and both["stale"] is False
    assert api.get("/api/customer-profiles/segment").json()["customers"] == release[1]["profiled"]
    refused = api.get("/api/customer-profiles/segment", params=[("c", "price:mixed"), ("c", "price:value-leaning")])
    assert refused.status_code == 400 and "one value of each" in refused.json()["error"]


def test_everyone_counts_each_action_row_once(release):
    facts, summary, actions, reviews, answers = release

    result = view(facts, parse([]), actions, reviews, answers, summary)

    profiled = set(facts["customers"])
    expected = sum(row["customer_id"] in profiled for row in actions)
    assert sum(cell["rows"] for cell in result["response"]["actions"].values()) + result["response"]["none"]["rows"] == expected


def test_the_tree_gives_each_condition_the_figures_the_segment_would_have():
    customers = {f"A{i}": customer(net_revenue_eur=10.0, profit_eur=4.0, months={"2026-01": [2, 10.0, 4.0]}) for i in range(4)} | {
        "B": customer(price="value-leaning", net_revenue_eur=20.0, profit_eur=10.0, months={"2026-01": [1, 20.0, 8.0]})}

    kpis = options(customers, parse([]))["price:mixed"]

    assert kpis == {"customers": 4, "orders": 8, "revenue_eur": 40.0, "profit_per_customer_eur": 4.0, "nps": None, "churn_rate": 0.0}


def test_nps_in_the_tree_needs_enough_answers():
    answered = {f"A{i}": customer(nps=[["2026-01", "promoter" if i < 25 else "detractor"]]) for i in range(MIN_GROUP + 10)}

    kpi = options(answered, parse([]))["price:mixed"]["nps"]

    assert kpi == round(100 * (25 - 15) / 40, 1)


def test_the_trend_gives_gross_profit_per_customer_who_ordered_and_leaves_nps_empty_where_there_are_too_few_answers():
    own = {f"C{i}": customer(months={"2026-01": [1, 10.0, 4.0]}, nps=[["2026-01", "promoter"]]) for i in range(MIN_GROUP)}
    stored = {"customers": own, "shares": {"cheaper": {cid: 0.1 * (i % 5) + 0.1 for i, cid in enumerate(own)}}, "product_names": {}}

    trend = view(stored, parse(["price:mixed"]), [], [], [], {"profiled": 30, "profiled_revenue_eur": 1.0, "profiled_profit_eur": 1.0, "gross_margin": 0.3})["trend"]["selected"]

    assert trend["profit_per_customer_eur"] == [4.0]
    assert trend["nps"] == [100.0], "thirty promoters in the window"


def test_churned_is_a_status_a_customer_has_one_of():
    with pytest.raises(ValueError, match="one value of each"):
        parse(["status:churned", "status:active"])
    customers = {"A": customer(status="churned", churned=True), "B": customer()}

    assert members(customers, parse(["status:churned"])) == ["A"]


def test_the_tree_gives_each_condition_its_churn_rate():
    customers = {"A": customer(churned=True), "B": customer(churned=False), "C": customer(price="value-leaning", churned=True)}

    assert options(customers, parse([]))["price:mixed"]["churn_rate"] == 0.5


def test_the_churn_trend_is_the_share_who_had_ordered_and_have_not_in_the_three_months_up_to_each_month():
    """The same rule the churned flag uses at the end of the data: no order in the last three months."""
    own = {f"C{i}": customer(months={"2026-01": [1, 10.0, 4.0]}, churned=True, status="churned") for i in range(MIN_GROUP)}
    own["Z"] = customer(months={"2026-04": [1, 10.0, 4.0]})
    stored = {"customers": own, "shares": {"cheaper": {cid: 0.1 * (i % 5) + 0.1 for i, cid in enumerate(own)}}, "product_names": {}}

    trend = view(stored, parse([]), [], [], [], {"profiled": 31, "profiled_revenue_eur": 1.0, "profiled_profit_eur": 1.0, "gross_margin": 0.3})["trend"]["selected"]

    assert trend["months"] == ["2026-01", "2026-04"]
    assert trend["churn_rate"] == [0.0, round(30 / 31, 3)], "in January all thirty ordered; by April those thirty had not for three months"


def test_the_ranking_route_places_the_selection_and_refuses_an_unknown_preference(release):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.customer_profile_routes import router

    app = FastAPI()
    app.include_router(router)
    api = TestClient(app)

    ranked = api.get("/api/customer-profiles/ranking", params=[("var", "pet:dog"), ("c", "price:premium-leaning")]).json()
    assert ranked["label"] == "Lines bought for: dog" and ranked["key"] == "price:premium-leaning"
    assert api.get("/api/customer-profiles/ranking", params={"var": "colour"}).status_code == 400


def test_the_segment_route_adds_a_period_against_the_one_before_and_says_when_there_is_none(release):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.customer_profile_routes import router

    app = FastAPI()
    app.include_router(router)
    api = TestClient(app)
    months = api.get("/api/customer-profiles/segment").json()["trend"]["selected"]["months"]

    asked = api.get("/api/customer-profiles/segment", params={"c": "pets:dog", "start": months[-6], "end": months[-1]}).json()["period"]

    assert asked["months"] == 6 and asked["previous"] == {"from": months[-12], "to": months[-7]}
    assert set(asked["figures"]) == {"customers", "orders", "revenue_eur", "profit_per_customer_eur", "nps", "churn_rate"}
    assert set(asked["all"]) == set(asked["figures"])
    assert "period" not in api.get("/api/customer-profiles/segment", params={"c": "pets:dog"}).json()
    early = api.get("/api/customer-profiles/segment", params={"start": months[0], "end": months[5]}).json()["period"]
    assert early["previous"] is None and "No previous period" in early["reason"]
    assert api.get("/api/customer-profiles/segment", params={"start": months[-6]}).status_code == 400
    assert api.get("/api/customer-profiles/segment", params={"start": months[-1], "end": months[0]}).status_code == 400


def test_a_period_with_nothing_ticked_adds_what_was_bought_and_which_segments_moved_against_the_period_before(release):
    """The Preferences and Other segments tabs have nothing to compare a segment with when none is ticked; the period before is what they read."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from src.customer_profile_routes import router

    app = FastAPI()
    app.include_router(router)
    api = TestClient(app)
    months = api.get("/api/customer-profiles/segment").json()["trend"]["selected"]["months"]
    span = {"start": months[-6], "end": months[-1]}

    everyone = api.get("/api/customer-profiles/segment", params=span).json()["period"]
    ticked = api.get("/api/customer-profiles/segment", params={"c": "pets:dog", **span}).json()["period"]

    assert {r["kind"] for r in everyone["preferences"]} == {"Category", "Brand"}
    assert all(r["customers"] >= MIN_GROUP for r in everyone["segments"]) and everyone["segments"]
    assert {"trait", "value", "change", "z", "clear"} <= set(everyone["segments"][0])
    assert "preferences" not in ticked and "segments" not in ticked, "with a segment ticked the tabs compare it with the customers outside it"


def test_a_customer_can_be_selected_by_region_by_a_category_and_by_a_brand_they_bought():
    from src.customer_selection import FILTERS

    assert FILTERS == ("region", "category", "brand", "review", "stars", "nps", "theme")
    customers = {"A": customer(region="helsinki", categories=["dry-food", "toys"], brands=["Tundrafield"]),
                 "B": customer(region="turku", categories=["dry-food"], brands=["Wildmarrow", "Tundrafield"]),
                 "C": customer(region="helsinki", categories=["litter"], brands=["Wildmarrow"])}

    assert members(customers, parse(["region:helsinki"])) == ["A", "C"]
    assert members(customers, parse(["category:dry-food"])) == ["A", "B"]
    assert members(customers, parse(["brand:Wildmarrow", "region:helsinki"])) == ["C"]
    assert members(customers, parse(["category:dry-food", "category:toys"])) == ["A"], "a customer buys in several categories"


def test_a_customer_lives_in_one_region_so_two_are_refused_but_two_categories_are_not():
    with pytest.raises(ValueError, match="one value of each"):
        parse(["region:helsinki", "region:turku"])
    assert parse(["category:toys", "category:dry-food"]) == [("category", "dry-food"), ("category", "toys")]


def test_the_tree_offers_every_region_category_and_brand_with_the_figures_it_would_give():
    customers = {"A": customer(region="helsinki", categories=["dry-food"], brands=["Tundrafield"]),
                 "B": customer(region="turku", categories=["dry-food", "toys"], brands=["Wildmarrow"])}

    counts = {condition: kpis["customers"] for condition, kpis in options(customers, parse([])).items()}

    assert counts["region:helsinki"] == 1 and counts["region:turku"] == 1
    assert counts["category:dry-food"] == 2 and counts["category:toys"] == 1
    assert counts["brand:Tundrafield"] == 1


def test_the_stored_facts_say_where_each_customer_lives_and_what_they_bought(release):
    one = next(iter(release[0]["customers"].values()))

    assert one["region"] in {"helsinki", "espoo", "tampere", "turku", "oulu", "jyvaskyla"}
    assert one["categories"] == sorted(set(one["categories"])) and one["brands"] == sorted(set(one["brands"]))


def test_a_customer_can_be_selected_by_what_their_reviews_were_about_and_how_they_answered_the_nps_survey():
    customers = {"A": customer(review_topics=["quality", "praise"], nps_groups=["detractor"]),
                 "B": customer(review_topics=["praise"], nps_groups=["promoter", "passive"]),
                 "C": customer(review_topics=[], nps_groups=[])}

    assert members(customers, parse(["review:quality"])) == ["A"]
    assert members(customers, parse(["review:praise"])) == ["A", "B"]
    assert members(customers, parse(["nps:promoter"])) == ["B"]
    assert members(customers, parse(["review:praise", "nps:detractor"])) == ["A"]
    assert {"review:quality", "review:praise", "nps:detractor", "nps:promoter", "nps:passive"} <= set(options(customers, parse([])))


def test_the_stored_facts_say_what_each_customers_reviews_were_about_and_how_they_answered_the_survey(release):
    topics = {t for c in release[0]["customers"].values() for t in c["review_topics"]}
    groups = {g for c in release[0]["customers"].values() for g in c["nps_groups"]}

    assert topics == {"praise", "question", "quality", "shipping", "fit"} and groups == {"promoter", "passive", "detractor"}
    assert all(c["nps_groups"] == sorted({g for _, g in c["nps"]}) for c in release[0]["customers"].values())


def test_the_options_of_a_selection_are_counted_from_per_condition_lists_not_by_rescanning_everyone(release, monkeypatch):
    # ~60 conditions, each a different selection of the same customers. Asking every customer about every condition for each of them took 0.35 s here and
    # 2-5 s on the demo host. Counted, not timed: a clock on a busy machine fails for the wrong reason.
    import src.customer_selection as selection

    asked = []
    monkeypatch.setattr(selection, "meets", lambda *args: asked.append(args) or True)

    offered = options(release[0]["customers"], parse(["pets:dog", "price:mixed"]))

    assert len(offered) > 50 and asked == [], "an option is an intersection of lists made once; no customer is asked about a condition again"


def test_a_customer_can_be_selected_by_the_stars_of_a_review_they_wrote():
    customers = {"A": customer(review_stars=["1", "5"]), "B": customer(review_stars=["5"]), "C": customer(review_stars=[])}

    assert members(customers, parse(["stars:5"])) == ["A", "B"]
    assert members(customers, parse(["stars:1"])) == ["A"]
    assert members(customers, parse(["stars:5", "stars:1"])) == ["A"], "a customer can have written reviews of several kinds"
    assert {"stars:1", "stars:5"} <= set(options(customers, parse([])))


def test_the_stored_facts_say_which_star_ratings_each_customer_wrote():
    import json
    from pathlib import Path

    reviews = json.loads((Path(__file__).resolve().parent.parent / "data" / "reviews.json").read_text())
    written = {}
    for r in reviews:
        written.setdefault(r["customer_id"], set()).add(str(r["rating"]))

    for cid, c in facts()["customers"].items():
        assert c["review_stars"] == sorted(written.get(cid, set()), reverse=True), cid


def test_a_customer_can_be_selected_by_the_theme_they_wrote_about():
    customers = {"A": customer(themes=["late-delivery", "damaged-packaging"]), "B": customer(themes=["late-delivery"]), "C": customer(themes=[])}

    assert members(customers, parse(["theme:late-delivery"])) == ["A", "B"]
    assert members(customers, parse(["theme:damaged-packaging", "theme:late-delivery"])) == ["A"]
    assert {"theme:late-delivery", "theme:damaged-packaging"} <= set(options(customers, parse([])))


def test_the_stored_facts_list_the_themes_of_each_customers_reviews_and_survey_comments(release):
    import json
    from pathlib import Path

    from src.feedback_themes import themes_of

    data = Path(__file__).resolve().parent.parent / "data"
    written: dict[str, set[str]] = {}
    for r in json.loads((data / "reviews.json").read_text()):
        written.setdefault(r["customer_id"], set()).update(themes_of(r["text"]))
    for a in json.loads((data / "nps_responses.json").read_text()):
        written.setdefault(a["customer"], set()).update(themes_of(a.get("comment")))

    assert all(c["themes"] == sorted(written.get(cid, ())) for cid, c in release[0]["customers"].items())
    assert any(c["themes"] for c in release[0]["customers"].values())
