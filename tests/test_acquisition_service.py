"""The Acquisition view's rates and the answers it refuses to read loosely (ADR 0040)."""

import pytest

import collections
import json
from pathlib import Path

from src.acquisition_service import SOURCES, conversion_population, get_acquisition, source_queries, source_row, wilson
from src.aito_client import AitoError


def test_a_small_cohort_gets_a_wide_interval_that_stays_inside_zero_and_one():
    small, large = wilson(3, 10), wilson(300, 1000)

    assert 0.0 <= small.low < small.share < small.high <= 1.0
    assert small.high - small.low > large.high - large.low
    assert wilson(0, 20).low == 0.0 and wilson(20, 20).high == 1.0


def test_a_rate_over_no_rows_fails_loudly():
    with pytest.raises(AitoError, match="no interval"):
        wilson(0, 0)


def answers(*, regular_lift=1.37, true_hit=True, source="organic_search"):
    hit = {"feature": True, "$p": 0.7,
           "$why": {"factors": [{"type": "relatedPropositionLift", "proposition": {"first_source": source},
                                 "value": regular_lift}]}}
    # the conversion population (a new visitor's sessions: landing or first order) counted once, then its first orders
    return [{"total": 1000}, {"total": 30}, {"total": 100}, {"total": 70},
            {"hits": [hit] if true_hit else [{"feature": False, "$p": 0.3}]}]


def landing(category="toys", lift=2.5):
    return [{"related": {"landing_category": {"$has": category}}, "lift": lift},
            {"related": {"landing_category": {"$has": "wet-food"}}, "lift": 0.5}]


def test_a_source_row_reads_conversion_regulars_the_prediction_and_where_visitors_land():
    row = source_row("organic_search", answers(), landing())

    assert (row.sessions, row.conversion.successes) == (1000, 30)
    assert (row.labelled_customers, row.regular.successes) == (100, 70)
    assert (row.predicted_regular, row.source_lift) == (0.7, 1.37)
    assert [(l.category, l.lift) for l in row.landing] == [("toys", 2.5)]


def test_a_prediction_without_a_true_hit_or_without_the_sources_lift_fails_loudly():
    with pytest.raises(AitoError, match="no `true` hit"):
        source_row("organic_search", answers(true_hit=False), landing())
    wrong = answers()
    wrong[4]["hits"][0]["$why"]["factors"] = []
    with pytest.raises(AitoError, match="expected one"):
        source_row("organic_search", wrong, landing())


class BasketClient:
    """Answers `get_acquisition`: every source reads the same counts; the regulars' first baskets hold six
    categories with enough rows to be tested, two of which differ from the rest by far."""

    def batch(self, queries):
        per_source = len(queries) // len(SOURCES)
        return [a for source in SOURCES for a in answers(source=source)][:per_source * len(SOURCES)]

    def relate(self, *, table, where, relate_field, limit):
        if relate_field == "landing_category":
            return {"hits": landing()}
        strong = {"fs": {"fOnCondition": 150, "fCondition": 300, "f": 200, "n": 1000}, "lift": 2.5}
        weak = {"fs": {"fOnCondition": 60, "fCondition": 300, "f": 200, "n": 1000}, "lift": 1.0}
        return {"hits": [{"related": {relate_field: {"$has": f"category-{i}"}}, **(strong if i < 2 else weak)}
                         for i in range(6)]}


def test_the_first_basket_threshold_counts_the_categories_tested_not_the_rows_shown():
    acquisition = get_acquisition(BasketClient())

    shown = len(acquisition.regular_basket)
    significance = acquisition.regular_basket_significance
    assert shown == 2                       # only two clear the bar ...
    assert significance.tested == 6         # ... of the six that were tested,
    assert significance.z == pytest.approx(2.64, abs=0.01)   # at the Bonferroni z for six tests, not 1.96


# ── Conversion as ONE population carrying a 0/1 field (ready for E2's $mean; docs/notes/2026-12-22-engine-gaps-for-ambientia.md) ──

def test_conversion_is_counted_over_one_population_and_its_first_orders_within_it():
    population = conversion_population("email")
    assert population == {"$and": [{"source": "email"}, {"$or": [{"surface": "landing"}, {"first_order": True}]}]}
    sessions, first_orders = source_queries("email")[:2]
    assert sessions == {"from": "contexts", "where": population, "limit": 0}
    assert first_orders == {"from": "contexts", "where": {"$and": [population, {"first_order": True}]}, "limit": 0}


def test_the_conversion_number_is_unchanged_from_the_two_count_version():
    # before: sessions = landing (970) + first orders (30), then wilson(first orders, sessions); now the population answers 1000 itself
    row = source_row("organic_search", answers(), landing())
    assert row.sessions == 1000 and row.conversion == wilson(30, 970 + 30)


def test_the_release_data_makes_the_population_the_old_sum():
    # what the restructure relies on, checked on the generated release (data/contexts.json; the deployed env holds the same rows):
    # `first_order` is a boolean on every row, and the landing and first-order sets do not overlap, so the union's count IS the old sum
    rows = json.loads((Path(__file__).resolve().parents[1] / "data" / "contexts.json").read_text())
    assert all(isinstance(r.get("first_order"), bool) for r in rows)
    per = collections.defaultdict(collections.Counter)
    for r in rows:
        landing_row, first = r.get("surface") == "landing", r["first_order"] is True
        if landing_row or first:
            c = per[r["source"]]
            c["union"] += 1
            c["landing"] += landing_row
            c["first"] += first
    assert set(per) == set(SOURCES)
    for source, c in per.items():
        assert c["union"] == c["landing"] + c["first"], source

