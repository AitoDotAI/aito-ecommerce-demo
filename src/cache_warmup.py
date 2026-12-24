"""Cache warmup — pre-compute every cacheable endpoint once.

Single source of truth for "what to warm" and "in what order".
Called from two sites:

  - `src/app.py` on import — kicks off a daemon thread that calls
    `warm_all(client)` so the server stays responsive while
    warmup runs in the background.
  - `./do reset-data` — calls `warm_all(client)` synchronously
    after the data upload completes. This populates the L2
    `prediction_cache` Aito table so the next `./do dev` boot is
    fast even on the very first request.

Without the latter, the first boot after `reset-data` hits cold
light endpoints. With it, every light endpoint is warm before the
dev server even starts.

Scope: this warms the remaining light, parameterised views (For You /
Smart Search per persona, plus the small ad-hoc ones) and the Patterns, Reviews
and Acquisition sections (`analytics_sections.py`). The six heavy
endpoints (demand, retention, supply)
AND the Overview landing page are precompute-and-served via
`./do precompute` (ADR 0024), not lazily cached here — that is what
removes their cold cost on the read-only public deploy, where this
lazy L2 layer is disabled. The Overview is precomputed despite being
light because it is the entry view: its cold cost is the first thing
every visitor would feel.
"""

from __future__ import annotations

import logging
import time

from src.aito_client import AitoClient
from src.search_service import smart_search
from src.recommend_service import get_for_you
from src.filling_service import get_filling
from src import analytics_sections
from src.review_triage_service import get_review_triage
from src.kpi_answers import warm_churn_scores

logger = logging.getLogger(__name__)


def warm_all(client: AitoClient, *, verbose: bool = True) -> None:
    """Pre-compute every cacheable endpoint once.

    Order: cheap endpoints first, then the four slowest. Each
    service's `cache.set(...)` populates both the in-memory L1
    and the Aito-backed L2 layer, so subsequent process restarts
    find the L2 already warm and L1 fills again on this same
    boot's request path.

    Everything runs sequentially: the
    `_estimate`-heavy endpoints each fan out internally to ~20
    parallel Aito calls, so stacking *them* in parallel here
    blows past Aito's `inFlightWeight` capacity (48) and yields
    429 server-overloaded — leaving those endpoints cold, which
    is the opposite of what warmup is for.

    `verbose=True` prints per-endpoint timing.
    """
    if not client.check_connectivity():
        if verbose:
            print("  Aito unreachable — skipping cache warmup.")
        return

    def warm_or_skip(name: str, compute_fn) -> None:
        try:
            t0 = time.perf_counter()
            compute_fn()
            ms = int((time.perf_counter() - t0) * 1000)
            if verbose:
                print(f"  warm: {name:32s} ({ms} ms)")
        except Exception as exc:
            if verbose:
                print(f"  warm ERR {name}: {exc}")

    if verbose:
        print("Warming cache…")

    endpoints = [
        # overview is precompute-served (ADR 0024), not warmed here.
        ("for-you maija",    lambda: get_for_you(client, persona_id="maija")),
        ("for-you olli",     lambda: get_for_you(client, persona_id="olli")),
        ("for-you saara",    lambda: get_for_you(client, persona_id="saara")),
        ("smart-search food (saara)",
         lambda: smart_search(client, query="food", persona_id="saara")),
        ("smart-search food (maija)",
         lambda: smart_search(client, query="food", persona_id="maija")),
        ("smart-search food (olli)",
         lambda: smart_search(client, query="food", persona_id="olli")),
        ("product-filling",    lambda: get_filling(client)),
        ("review-triage",      lambda: get_review_triage(client)),
        # The heavy endpoints (demand, retention, supply)
        # are deliberately NOT warmed here. They are
        # precompute-and-served from the Aito `precompute_entries` table
        # via `./do precompute` (ADR 0024) — offline snapshots read at
        # request time — so warming them lazily would double the work
        # and reintroduce the cold cost this split was made to remove.
    ]
    for name, fn in endpoints:
        warm_or_skip(name, fn)

    # The KPI dashboard's churn scores (td-20261224134954634400): the forecast and the actions share them, 2,034 `_predict`s. A failure is
    # LOGGED whatever `verbose` says and nothing is cached, so the first visitor scores as without the warm-up.
    try:
        t0 = time.perf_counter()
        n = warm_churn_scores(client)
        if verbose:
            print(f"  warm: {'kpi churn scores':32s} ({int((time.perf_counter() - t0) * 1000)} ms, {n} customers)")
    except Exception as exc:
        logger.warning("Cache warm-up of the KPI churn scores failed (%s: %s); the churn panel scores on its first request instead.",
                       type(exc).__name__, exc)

    # The Patterns, Reviews and Acquisition sections (kept for hours; the release gate drops them on a new release).
    analytics_sections.warm(client, verbose=verbose)

    if verbose:
        print("Cache warm.")
