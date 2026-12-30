"""The evaluation report (booking_demo/evaluate.py), run with the planted truth as the predictor."""

import pytest

from booking_demo.evaluate import TruthPredictor, rain_gap, run, smoothness
from booking_demo.generator import generate


@pytest.fixture(scope="module")
def world():
    return generate(seed=42, n_requests=1500)


def test_the_truth_is_smooth_between_100_and_101_people(world):
    edge, step, rows = smoothness(TruthPredictor(world.venues), world.answer_key, world)
    assert edge < 0.01 and step < 0.05 and rows > 20


def test_the_truth_has_no_gap_between_its_rain_drop_and_itself(world):
    gap, n = rain_gap(TruthPredictor(world.venues), world.answer_key, world)
    assert gap == pytest.approx(0.0) and n > 5


def test_the_report_names_what_each_number_rests_on_and_passes_the_truth(world):
    text = run(world, {"truth": TruthPredictor(world.venues)}, limit=100)

    assert "100 held-out requests" in text and "requests)" in text and "held-out proposals" in text
    assert "M1 hit@3" in text and "PASS" in text and "MISS" not in text.split("M4")[0]


def test_the_aito_predictor_does_not_reuse_an_answer_across_sizes_that_ask_the_same_bands_with_other_weights():
    from booking_demo.aito_predictor import AitoPredictor

    class Client:
        def batch(self, queries):
            return [{"hits": [{"feature": True, "$p": 0.9 if "100-199" in q["where"]["size_band"] else 0.1}]} for q in queries]

    venues = [{"venue_id": "v1", "type": "resort", "price_per_head": 100, "capacity_max": 1000, "capacity_band": "500+", "outdoor": False}]
    request = {"buyer_type": "corporate", "event_kind": "conference", "city": "Bangalore", "month": 1, "lead_days": 90, "budget_per_head": 120, "origin": "domestic"}
    predictor = AitoPredictor(Client(), venues, "id")

    small = predictor.accept({**request, "group_size": 80}, {"venue": "v1"})
    larger = predictor.accept({**request, "group_size": 120}, {"venue": "v1"})

    assert larger > small + 0.1
