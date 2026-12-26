"""The pure parts of the Retention euro book (td-20261123174836579935, docs/verification/retention-euro-prereg.md).

The truth is the generator's own: its planted lifts (`data.customer_actions._lifts`), its base chain, and each customer's
true order value. Aito's ranking is only ever compared against that truth, never against itself.
"""

from __future__ import annotations

import math

import pytest

from scripts.retention_euro_lib import (
    SPEND_SIGMA, band_value_errors, best_constant_action, paired_interval, policy_regrets, true_net, true_order_value,
)
from src.retention_actions import CANDIDATES, candidates_for

CTX = {"recency_bucket": "180d+", "spend_band": "mid", "offer_buyer": "rarely", "open_issue": "none",
       "email_history": "ignored", "tracking_consent": "yes"}
BY_LABEL = {c.label: c for c in CANDIDATES}


def test_true_order_value_is_the_generators_mean_spend_of_a_buyer():
    # the generator draws spend = typical × exp(N(0, σ²)); its mean is typical × exp(σ²/2)
    assert true_order_value(total_orders=4, total_spent_eur=200.0) == pytest.approx(50.0 * math.exp(SPEND_SIGMA ** 2 / 2))
    assert true_order_value(total_orders=0, total_spent_eur=0.0) == pytest.approx(40.0 * math.exp(SPEND_SIGMA ** 2 / 2))
    assert true_order_value(total_orders=1, total_spent_eur=900.0) == pytest.approx(200.0 * math.exp(SPEND_SIGMA ** 2 / 2))


def test_true_net_follows_the_planted_lift_a_voucher_brings_back_a_lapsed_customer():
    v = 50.0
    none = true_net(CTX, BY_LABEL["No action"], v)
    ten = true_net(CTX, BY_LABEL["€10 voucher"], v)
    assert ten > none                                  # A3: 180d+ and a voucher, visit × 2.2 × 1.15
    lapsed_not = {**CTX, "recency_bucket": "0-90d"}
    assert true_net(lapsed_not, BY_LABEL["€10 voucher"], v) - true_net(lapsed_not, BY_LABEL["No action"], v) < ten - none


def test_policy_regrets_against_the_truths_best_per_customer():
    truth = {"c1": {"No action": 1.0, "Email": 3.0}, "c2": {"No action": 2.0, "Email": 0.5}}
    r = policy_regrets(truth, {"aito": {"c1": "Email", "c2": "Email"}, "never": {"c1": "No action", "c2": "No action"}})
    assert r["aito"] == {"c1": 0.0, "c2": 1.5}
    assert r["never"] == {"c1": 2.0, "c2": 0.0}


def test_a_pick_outside_the_customers_candidates_is_refused_not_scored():
    with pytest.raises(KeyError, match="c1"):
        policy_regrets({"c1": {"No action": 1.0}}, {"aito": {"c1": "Personalised ad"}})


def test_best_constant_action_is_the_single_action_with_the_least_mean_regret_where_it_is_allowed():
    truth = {"c1": {"No action": 1.0, "Email": 3.0, "Personalised ad": 9.0},
             "c2": {"No action": 2.0, "Email": 0.5}}                   # no ad for c2 (no consent): it falls back to no action
    label, picks = best_constant_action(truth)
    assert label == "Personalised ad"
    assert picks == {"c1": "Personalised ad", "c2": "No action"}


def test_paired_interval_is_reproducible_and_brackets_the_mean():
    a = {f"c{i}": float(i % 3) for i in range(60)}
    b = {f"c{i}": float(i % 3) + 1.0 for i in range(60)}
    mean, lo, hi = paired_interval(a, b, resamples=2000, seed=1)
    assert mean == pytest.approx(-1.0) and lo == pytest.approx(-1.0) and hi == pytest.approx(-1.0)
    assert paired_interval(a, {k: v + (1 if k < "c3" else 0) for k, v in a.items()}, resamples=500, seed=1) == \
        paired_interval(a, {k: v + (1 if k < "c3" else 0) for k, v in a.items()}, resamples=500, seed=1)


def test_band_value_errors_compare_the_estimate_with_the_buyers_true_mean_per_band():
    buyers = [("low", 20.0), ("low", 30.0), ("high", 100.0)]
    errs = band_value_errors({"low": 27.5, "high": 90.0}, buyers, min_buyers=2)
    assert errs["low"] == {"estimate": 27.5, "truth": 25.0, "relative_error": pytest.approx(0.10), "n": 2, "judged": True}
    assert errs["high"]["judged"] is False                  # 1 buyer < the minimum: reported, not judged
    assert errs["high"]["relative_error"] == pytest.approx(-0.10)


def test_band_value_errors_refuse_a_band_with_no_estimate():
    with pytest.raises(KeyError, match="mid"):
        band_value_errors({"low": 20.0}, [("mid", 50.0)])


def test_candidates_are_the_apps_own():
    # the book ranks exactly what Retention offers: no ad without consent
    assert "Personalised ad" not in {c.label for c in candidates_for({**CTX, "tracking_consent": "no"})}


# ── the runner's guards (scripts/retention_euro_book.py) ──

def test_the_book_refuses_a_non_loopback_engine(monkeypatch):
    from scripts import retention_euro_book as book
    monkeypatch.setenv("AITO_API_URL", "https://shared.aito.ai/db/x")
    with pytest.raises(SystemExit):
        book.check_guards("dev")


def test_the_book_refuses_a_judged_seed_until_the_prereg_is_frozen(monkeypatch, tmp_path):
    from scripts import retention_euro_book as book
    monkeypatch.setenv("AITO_API_URL", "http://127.0.0.1:19851")
    draft = tmp_path / "prereg.md"
    draft.write_text("Status: DRAFT, pending\n")
    monkeypatch.setattr(book, "PREREG", draft)
    book.check_guards("dev")                       # the development set runs on a draft
    with pytest.raises(SystemExit):
        book.check_guards("judged", customers=book.JUDGED_CUSTOMERS)
    draft.write_text("Status: FROZEN (2026-12-xx)\n")
    book.check_guards("judged", customers=book.JUDGED_CUSTOMERS)


def test_the_book_runs_only_the_declared_sets_and_their_declared_seeds(monkeypatch):
    from scripts import retention_euro_book as book
    monkeypatch.setenv("AITO_API_URL", "http://127.0.0.1:19851")
    with pytest.raises(SystemExit):
        book.check_guards("42")
    assert book.SETS["dev"] == ([3101, 3112, 3113], 1)
    assert book.SETS["judged"] == ([3102, 3106, 3107, 3108, 3109, 3114, 3117, 3118, 3119, 3120, 3122, 3123], 3)
    prereg = book.PREREG.read_text(encoding="utf-8")
    for seed in book.SETS["dev"][0] + book.SETS["judged"][0]:
        assert str(seed) in prereg, f"seed {seed} is not named in the prereg"


# ── seed admission: the generator refuses some seeds by its own assertions (3101: an incident line with 2 SKUs) ──

def test_admit_seeds_takes_the_first_that_generate_in_the_declared_order_and_records_the_rest():
    from scripts.retention_euro_lib import admit_seeds

    def generate(seed):
        if seed in (2, 4):
            raise AssertionError(f"incident line x has 2 SKUs, need 3 ({seed})")
        return f"data-{seed}"

    admitted, skipped = admit_seeds([1, 2, 3, 4, 5, 6], want=3, generate=generate)
    assert admitted == [(1, "data-1"), (3, "data-3"), (5, "data-5")]
    assert [s for s, _ in skipped] == [2, 4]
    assert "2 SKUs" in skipped[0][1]


def test_admit_seeds_fails_loudly_when_the_list_runs_out():
    from scripts.retention_euro_lib import admit_seeds
    with pytest.raises(RuntimeError, match="only 1 of 2"):
        admit_seeds([1, 2], want=2, generate=lambda s: (_ for _ in ()).throw(AssertionError("no")) if s == 2 else s)


def test_admit_seeds_does_not_swallow_a_non_assertion_error():
    from scripts.retention_euro_lib import admit_seeds
    with pytest.raises(ValueError):
        admit_seeds([1], want=1, generate=lambda s: (_ for _ in ()).throw(ValueError("a bug, not a refused seed")))


def test_generate_maps_a_refused_seed_to_assertion_error_and_anything_else_to_runtime_error(monkeypatch):
    from scripts import retention_euro_book as book
    monkeypatch.setattr(book, "_GENERATE", "import sys\nassert False, 'incident line x has 2 SKUs, need 3'\n")
    with pytest.raises(AssertionError, match="2 SKUs"):
        book.generate(1)
    monkeypatch.setattr(book, "_GENERATE", "raise ValueError('a bug')\n")
    with pytest.raises(RuntimeError, match="a bug"):
        book.generate(1)
    monkeypatch.setattr(book, "_GENERATE", "import sys, pathlib; (pathlib.Path(sys.argv[2]) / 'ok.json').write_text(sys.argv[3])\n")
    assert (book.generate(5, 4500) / "ok.json").read_text() == "4500"
    with pytest.raises(ValueError, match="only"):
        book.generate(5, 5000)


# ── Q2 pooled over the judged seeds (prereg 5a option 2): one test per band, judged on the pooled point ──

def test_pooled_band_errors_weigh_each_seed_by_its_buyers():
    from scripts.retention_euro_lib import pooled_band_errors
    per_seed = [
        {"low": {"estimate": 33.0, "truth": 30.0, "n": 100}, "mid": {"estimate": 50.0, "truth": 50.0, "n": 300}},
        {"low": {"estimate": 27.0, "truth": 30.0, "n": 300}, "mid": {"estimate": 55.0, "truth": 50.0, "n": 300}},
    ]
    pooled = pooled_band_errors(per_seed)
    # low: (100·33 + 300·27) / (100·30 + 300·30) − 1 = 11400 / 12000 − 1 = −0.05
    assert pooled["low"]["relative_error"] == pytest.approx(-0.05)
    assert pooled["low"]["n"] == 400 and pooled["low"]["per_seed"] == [pytest.approx(0.10), pytest.approx(-0.10)]
    assert pooled["mid"]["relative_error"] == pytest.approx(0.05)


def test_pooled_band_errors_refuse_a_band_missing_on_a_seed():
    from scripts.retention_euro_lib import pooled_band_errors
    with pytest.raises(KeyError, match="mid"):
        pooled_band_errors([{"low": {"estimate": 1.0, "truth": 1.0, "n": 1}, "mid": {"estimate": 1.0, "truth": 1.0, "n": 1}},
                            {"low": {"estimate": 1.0, "truth": 1.0, "n": 1}}])


def test_the_judged_seeds_run_only_at_the_frozen_customer_count(monkeypatch, tmp_path):
    from scripts import retention_euro_book as book
    monkeypatch.setenv("AITO_API_URL", "http://127.0.0.1:19851")
    frozen = tmp_path / "prereg.md"
    frozen.write_text("Status: FROZEN 23.12.2026\n")
    monkeypatch.setattr(book, "PREREG", frozen)
    book.check_guards("judged", customers=book.JUDGED_CUSTOMERS)
    with pytest.raises(SystemExit):
        book.check_guards("judged", customers=3000)
    book.check_guards("dev", customers=3000)            # the development set may run either size
    assert book.JUDGED_CUSTOMERS == 4500
