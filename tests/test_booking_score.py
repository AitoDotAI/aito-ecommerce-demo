"""The booking scorer (booking_demo/score.py), tested with predictors whose answer is known."""

import math
import random

import pytest

from booking_demo import score
from booking_demo.generator import generate


@pytest.fixture(scope="module")
def world():
    return generate(seed=42, n_requests=3000)


class RandomPredictor:
    def __init__(self): self.rng = random.Random(1)
    def accept(self, request, venue): return self.rng.random()
    def extra(self, request, venue, extra): return self.rng.random()


def test_the_oracle_reads_perfect_on_every_measure(world):
    oracle, key = score.Oracle(), world.answer_key
    hit, _, n = score.hit_at_3(oracle, key)
    chosen, best, _ = score.regret(oracle, key)
    assert hit == 1.0 and n > 100 and math.isclose(chosen, best)
    assert score.mean_spearman(oracle, key)[0] == pytest.approx(1.0)
    assert score.extras_precision_at_3(oracle, key)[0] == 3.0
    assert score.rating_residual_gap(oracle, world, key) == pytest.approx(0.0)


def test_a_random_order_scores_what_random_should_and_closes_none_of_the_gap(world):
    hit, random_hit, _ = score.hit_at_3(RandomPredictor(), world.answer_key)
    assert abs(hit - random_hit) < 0.06
    b = score.Baselines(world, "B4")
    chosen, best, _ = score.regret(RandomPredictor(), world.answer_key)
    base, _, _ = score.regret(b, world.answer_key)
    assert score.closure(chosen, base, best) < 0.2


def test_a_baseline_that_never_proposes_a_venue_cannot_find_it_as_the_best(world):
    rare = score.requests_with_rare_best(world, world.answer_key)
    assert rare, "the log is biased: some held-out requests have a rarely proposed venue as the planted best"
    popular = score.Baselines(world, "B1")
    assert score.hit_at_3(popular, rare)[0] < score.hit_at_3(popular, world.answer_key)[0]


def test_brier_of_the_truth_beats_the_constant_rate(world):
    class Truth(score.Oracle): pass
    model, constant, n = score.brier(Truth(), world, world.answer_key)
    assert model < constant and n > 500


def test_spearman_handles_ties_and_constants():
    assert score.spearman([1, 2, 3], [10, 20, 30]) == pytest.approx(1.0)
    assert score.spearman([1, 2, 3], [3, 2, 1]) == pytest.approx(-1.0)
    assert math.isnan(score.spearman([1, 1, 1], [1, 2, 3]))
