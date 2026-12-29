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
