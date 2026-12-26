"""HTTP client for Aito's predictive database API.

Thin wrapper — each method maps directly to an Aito REST endpoint.
No abstraction beyond authentication and error handling. An outside
developer reading this file should see exactly what HTTP calls are
made and what response shapes come back.

Aito API docs: https://aito.ai/docs/api/

Single-tenant: this client is constructed once at startup from
`Config` and shared across every request. Multi-tenant routing was
dropped vs. `aito-erp-demo`; if you need it back, lift it whole from
that repo rather than half-implementing it here.
"""

import logging
import time
from typing import Any

import httpx

from src.aito_compat import adapt_request, normalize_response
from src.config import Config
from src import timing


class AitoError(Exception):
    """Raised when an Aito API call fails.

    Includes the HTTP status and response body so the caller has enough
    context to diagnose without a debugger.
    """

    def __init__(self, message: str, status_code: int | None = None, body: Any = None):
        self.status_code = status_code
        self.body = body
        super().__init__(message)


class ReadOnlyClientError(RuntimeError):
    """A write was attempted through a client that may not make it (ADR 0043).

    Deliberately not an `AitoError`: several callers catch `AitoError` and
    carry on (the cache, the precompute store), and a write that reaches
    a master database must never be carried on from silently.
    """


# The query endpoints: every POST that reads. Anything else (`/data/...`,
# `/schema/...` with PUT or DELETE) writes.
READ_ENDPOINTS = frozenset({
    "/_predict", "/_recommend", "/_relate", "/_search", "/_match", "/_estimate",
    "/_aggregate", "/_batch", "/_evaluate", "/_query",
})

# What a client may change (ADR 0043):
WRITES_ANY = "any"      # the loaders and a sandbox branch's client
WRITES_NONE = "none"    # PetNord's database while sandboxes are configured
WRITES_ENVS = "envs"    # the sandbox database's master: create and delete branches, never data


class AitoClient:
    """Synchronous client for the Aito REST API."""

    def __init__(self, config: Config, *, writes: str = WRITES_ANY) -> None:
        if writes not in (WRITES_ANY, WRITES_NONE, WRITES_ENVS):
            raise ValueError(f"Unknown writes mode {writes!r}")
        self._config = config
        # While sandboxes are configured (ADR 0043), PetNord's client writes
        # nothing and the sandbox database's own client only manages its
        # branches: data is written only in a `tmp-` branch. The check is in
        # `_request`, the one place every call passes through.
        self.writes = writes
        self._base_url = config.aito_api_url
        # The whole v1/v2 switch lives here (ADR 0025): one assembled
        # base path, so every endpoint moves together.
        self._api_base = config.api_base
        self.use_v2 = config.use_v2
        self._headers = {
            "x-api-key": config.aito_api_key,
            "content-type": "application/json",
        }
        # Pooled `httpx.Client` — keeps the TCP+TLS connection alive
        # across requests. Without this each call pays a ~150 ms TLS
        # handshake (measured: 200-300 ms net vs 57 ms net with the
        # pool warm) which dominates server-side query latency. See
        # docs/notes/aito-perf-findings.md.
        #
        # httpx closes a connection after 5 s idle by default, so a view
        # opened a few seconds after the last one reconnects, and every
        # reconnect resolves the host again. Where DNS is slow (5 s
        # timeouts were measured on a demo laptop, 2026-10-24) that put
        # 3.5 s on most calls whose Aito time was 4 ms. Idle connections
        # are kept for 5 minutes, and the pool is sized for the parallel
        # calls a view makes.
        self._client = httpx.Client(
            headers=self._headers,
            timeout=90.0,
            limits=httpx.Limits(max_connections=40, max_keepalive_connections=20, keepalive_expiry=300.0),
        )

    @property
    def read_only(self) -> bool:
        return self.writes == WRITES_NONE

    @property
    def env(self) -> str:
        return self._config.aito_env

    def may(self, method: str, path: str) -> bool:
        """Whether this client may send `method path` (see WRITES_*)."""
        if is_read(method, path) or self.writes == WRITES_ANY:
            return True
        return self.writes == WRITES_ENVS and is_env_admin(method, path)

    def _url(self, path: str) -> str:
        """Every Aito URL is built here, from the configured base.

        Do NOT reintroduce a literal `/api/v1/` at a call site — that
        silently opts the call out of the v1/v2 toggle while still
        returning 200, which is exactly the failure the single
        chokepoint exists to prevent (ADR 0025).
        """
        return f"{self._api_base}{path}"

    def _request(self, method: str, path: str, json: dict | list | None = None) -> Any:
        """Make an HTTP request to Aito and return the parsed JSON response.

        Per-call timing is recorded onto the per-request timing context
        (when called inside a FastAPI handler) so the browser can render
        a latency pill from the `X-Aito-Calls` response header.

        We prefer Aito's own `x-aitoai-response-time` header (server-side
        processing time, in ms) over the httpx wall-clock, because the
        wall-clock includes server→Aito network round-trip which is not
        what the demo wants to surface as "this is what a query costs".
        We fall back to wall-clock when the header is absent (errors,
        connection failures, mocked responses).

        Raises `AitoError` on non-2xx status or connection failure.
        """
        # v1/v2 request + response translation happens here and nowhere
        # else, so every service module keeps reading v1's vocabulary
        # regardless of which API is configured (ADR 0025).
        if not self.may(method, path):
            raise ReadOnlyClientError(
                f"Refusing {method} {path} on {self._base_url} (env {self._config.aito_env}): "
                f"this client's writes are {self.writes!r}; lever writes go to a sandbox branch (ADR 0043)"
            )
        json = adapt_request(path, json, use_v2=self.use_v2)

        start = time.perf_counter()
        try:
            # 90 s timeout is set once on the pooled client (see
            # __init__). `_evaluate` against `order_lines` (37 k rows,
            # 200 held-out cases) routinely takes 20-60 s; other
            # endpoints are well under a second.
            response = self._client.request(method, self._url(path), json=json)
        except httpx.HTTPError as exc:
            timing.record_call(path, (time.perf_counter() - start) * 1000)
            raise AitoError(
                f"Aito request failed: {method} {path}: {exc}"
            ) from exc

        wall_ms = (time.perf_counter() - start) * 1000
        aito_ms_header = response.headers.get("x-aitoai-response-time")
        aito_ms: float | None = None
        if aito_ms_header:
            try:
                aito_ms = float(aito_ms_header)
            except ValueError:
                aito_ms = None
        ms = aito_ms if aito_ms is not None else wall_ms
        timing.record_call(path, ms)
        _trace_call(path, aito_ms=aito_ms, wall_ms=wall_ms)

        if response.status_code >= 400:
            raise AitoError(
                f"Aito returned {response.status_code} for {method} {path}: "
                f"{response.text[:500]}",
                status_code=response.status_code,
                body=response.text,
            )

        return normalize_response(response.json(), request_body=json)

    # ── Schema -------------------------------------------------------

    def get_schema(self) -> dict:
        """Fetch the database schema. Returns table definitions."""
        return self._request("GET", "/schema")

    def engine_version(self) -> str:
        """The Aito engine's version, which an Evidence result file records
        next to its numbers (ADR 0037). `GET /version` lives at the host's
        root, outside any database's path, and takes no key: sent with a
        database's key it answers 401."""
        url = httpx.URL(self._base_url)
        origin = f"{url.scheme}://{url.host}" + (f":{url.port}" if url.port else "")
        try:
            response = httpx.get(f"{origin}/version", timeout=10.0)
        except httpx.HTTPError as exc:
            raise AitoError(f"Aito request failed: GET /version: {exc}") from exc
        if response.status_code >= 400:
            raise AitoError(f"Aito returned {response.status_code} for GET /version: {response.text[:200]}",
                            status_code=response.status_code, body=response.text)
        body = response.json()
        if "version" not in body:
            raise AitoError(f"GET /version answered without a version: {str(body)[:200]}")
        return str(body["version"])

    def check_connectivity(self) -> bool:
        """True if the configured Aito instance is reachable + authenticated."""
        try:
            self.get_schema()
            return True
        except AitoError:
            return False

    # ── Query endpoints ---------------------------------------------
    #
    # Each method maps 1:1 to one Aito endpoint. Method signatures
    # mirror the JSON-body keys so the call site reads like the body
    # it sends. Every endpoint's body shape + response shape is
    # documented in `docs/aito-cheatsheet.md`.
    #
    # No method swallows errors or substitutes empty results on
    # failure — they all raise `AitoError`. Silent fallbacks teach
    # the wrong pattern to a reader of this code (CLAUDE.md prime
    # directive #2).

    def predict_rows(
        self,
        population: str | dict,
        predict_field: str,
        *,
        where: dict | None = None,
        limit: int = 10,
        select: list | None = None,
    ) -> dict:
        """`_predict` whose hits carry the predicted row's own fields.

        `population` is a table name, or a nested `from` that restricts the
        rows, e.g. one customer's orders:
        ``{"from": "orders", "where": {"order_id": {"$or": [...]}}}``.
        With no `select`, a prediction of a link (`product_sku`) returns the
        linked product's columns, and `skus.$feature` returns one hit per
        token of a Text column, the token in `feature`. With
        ``select=["$p", "$value"]``, each hit is just the probability and
        the predicted value (the UCI draft order, `src/uci_reorder_service.py`).
        """
        body: dict = {"from": population, "predict": predict_field, "limit": limit}
        if where is not None:
            body["where"] = where
        if select is not None:
            body["select"] = select
        return self._request("POST", "/_predict", json=body)

    def predict(
        self,
        table: str,
        where: dict,
        predict_field: str,
        *,
        limit: int = 10,
    ) -> dict:
        """Run a `_predict` query.

        Example:
            client.predict(
                table="products",
                where={"name": "Tundrafield Large Breed Adult", "pet_type": "dog"},
                predict_field="dietary",
            )

        Returns Aito's response with hits like
        ``{"$p": 0.94, "feature": "large-breed", "$why": {...}}``.

        Note: the predicted value comes back in ``feature``, not in
        a key named after the field. Selecting ``$why`` includes the
        per-pattern lift decomposition that powers ``WhyTooltip``.
        """
        body = {
            "from": table,
            "where": where,
            "predict": predict_field,
            "select": [
                "$p",
                "feature",
                {
                    "$why": {
                        "highlight": {
                            # Sentinel tags — frontend splits and renders
                            # without dangerouslySetInnerHTML. Both
                            # positive (lift > 1) AND negative (lift < 1)
                            # sentinels are set so the frontend never has
                            # to parse Aito's default `<font color>` HTML.
                            # See `docs/aito-cheatsheet.md` §Highlight.
                            "posPreTag":  "«",
                            "posPostTag": "»",
                            "negPreTag":  "‹",
                            "negPostTag": "›",
                        }
                    }
                },
            ],
            "limit": limit,
        }
        return self._request("POST", "/_predict", json=body)

    def recommend(
        self,
        table: str,
        where: dict,
        recommend_field: str,
        goal: dict,
        *,
        select: list | None = None,
        based_on: list[str] | None = None,
        limit: int = 8,
    ) -> dict:
        """Run a `_recommend` query — goal-driven ranking.

        For each candidate value of ``recommend_field``, Aito returns
        the probability that ``goal`` is satisfied given ``where``.
        Hits come back ranked by that probability.

        When ``recommend_field`` is a link column, Aito's default
        ``select`` already returns every column of the linked table
        — so the typical caller leaves ``select=None`` and reads
        ``hit["name"]``, ``hit["category"]``, etc. straight off.

        ``based_on`` lets the caller restrict (or skip) the
        prior-feature inference Aito applies on top of the goal
        probability. Field names are *relative to the recommend
        target*, e.g. ``["category", "brand"]`` when recommending
        ``product_sku``. Pass ``based_on=[]`` to skip prior-feature
        inference entirely — useful when the ``where`` clause
        already narrows the candidate pool tightly and you want the
        ranking to come purely from ``P(goal | candidate)``.

        Example (For You):
            client.recommend(
                table="order_lines",
                where={"orders.customer_id": "CUST-00001"},
                recommend_field="product_sku",
                goal={"returned": False},
                limit=8,
            )
        """
        body: dict = {
            "from": table,
            "where": where,
            "recommend": recommend_field,
            "goal": goal,
            "limit": limit,
        }
        if select is not None:
            body["select"] = select
        if based_on is not None:
            body["basedOn"] = based_on
        return self._request("POST", "/_recommend", json=body)

    def relate(
        self,
        table: str,
        where: dict,
        relate_field: str | dict,
        *,
        limit: int = 20,
    ) -> dict:
        """Run a `_relate` query — discover statistical co-occurrence.

        Example (Bought Together):
            client.relate(
                table="order_lines",
                where={"category": "dental-treats"},
                relate_field={
                    "$context": {"orders.order_lines.{category}": True}
                },
            )

        Hits include lift / fs (frequency stats) / ps (probability
        stats) so the UI can quote the actual multiplicative effect.
        """
        body: dict = {
            "from": table,
            "where": where,
            "relate": relate_field,
            "limit": limit,
        }
        return self._request("POST", "/_relate", json=body)

    def search(
        self,
        table: str,
        *,
        where: dict | None = None,
        order_by: str | dict | list | None = None,
        limit: int = 10,
        offset: int = 0,
        select: list | None = None,
        get: str | None = None,
    ) -> dict:
        """Run a `_search` query — retrieve matching rows.

        Free-text token matching needs the ``$match`` operator. A bare
        ``{"name": "food"}`` on a ``Text`` column is an EXACT-value
        comparison, so it matches a product literally called "food" and
        nothing else — which looks like a working query returning no
        rows, rather than an error.

        Example — Smart Search's baseline column (`search_service.
        _baseline_search`): BM25 over the name, no candidate filter:
            client.search(
                table="products",
                order_by={"$similarity": {"name": "dog food"}},
                select=["sku", "name", "$score"],
                limit=10,
            )
        ``$score`` there is the lift ``exp(θ·bm25)``; exactly 1.0 means no
        query word matched, and those rows come back in table order.

        ``get`` returns the rows a link column points to instead of the
        ``from`` rows: ``from: impressions, get: product_sku`` ranks
        *products* while ``where`` and ``$p`` read the impressions. That
        is how Smart Search's predictive column ranks the catalogue by
        purchase probability x text match in one query (API v2; see
        ``search_service.predictive_blend_body`` and ADR 0026).
        """
        body: dict = {"from": table, "limit": limit, "offset": offset}
        if get is not None:
            body["get"] = get
        if where is not None:
            body["where"] = where
        if order_by is not None:
            body["orderBy"] = order_by
        if select is not None:
            body["select"] = select
        return self._request("POST", "/_search", json=body)

    def match(
        self,
        table: str,
        where: dict,
        match_field: str,
        *,
        select: list | None = None,
        limit: int = 10,
    ) -> dict:
        """Run a `_match` query — find rows where ``match_field`` is
        statistically likely given ``where``.

        Distinct from ``_search``: ``_match`` ranks by the *match
        score* (Aito's belief that this row is what the query is
        looking for), not by the raw token-overlap score that
        ``_search`` uses. Use it when the query is "find similar"
        rather than "find matching tokens".
        """
        body: dict = {
            "from": table,
            "where": where,
            "match": match_field,
            "limit": limit,
        }
        if select is not None:
            body["select"] = select
        return self._request("POST", "/_match", json=body)

    def estimate(
        self,
        table: str,
        where: dict,
        estimate_field: str,
        *,
        model: str | None = None,
        with_why: bool = True,
    ) -> dict:
        """Run an `_estimate` query — expected-value regression.

        Where `_predict` returns ranked discrete hits with `$p`,
        `_estimate` returns the **expected value** of a numeric
        field given the `where` context. Natural fit for continuous
        regression (units sold, price, revenue) — `_predict` on
        Int columns picks one specific integer; `_estimate` returns
        the mean.

        K-NN under the hood by default. Set ``model="regression"``
        to use a linear-regression model with cleaner per-field
        contribution explanations in the response's `why` tree.

        Example (Demand Forecast):
            client.estimate(
                table="monthly_sales",
                where={"product_sku": "SKU-PT-0042",
                       "units_last_month": 12, "season": "spring"},
                estimate_field="units_sold",
            )
            # → {"estimate": 3.76, "why": {...weightedAverage tree...}}

        Returns ``{"estimate": float, "why": {...}}`` when
        ``with_why=True``; just ``{"estimate": float}`` otherwise.
        Setting ``with_why=False`` is cheaper — Aito skips the
        neighbor / coefficient computation.
        """
        body: dict = {
            "from": table,
            "where": where,
            "estimate": estimate_field,
            "select": ["estimate", "why"] if with_why else ["estimate"],
        }
        if model is not None:
            body["model"] = model
        return self._request("POST", "/_estimate", json=body)

    def aggregate(
        self,
        table: str,
        where: dict | None,
        aggregate_fields: list[str],
    ) -> dict:
        """Run an `_aggregate` query — server-side stats per column.

        Each entry in ``aggregate_fields`` is ``"<column>.<stat>"``
        where stat is one of ``$mean``, ``$min``, ``$max``,
        ``$variance``, ``$standardDeviation``. Aito computes them
        in one pass — much cheaper than fetching all rows and
        aggregating client-side.

        Example (Price Intelligence fair band):
            client.aggregate(
                table="product_states",
                where={"product_sku": "SKU-PT-0001"},
                aggregate_fields=[
                    "price_eur.$mean", "price_eur.$min",
                    "price_eur.$max", "price_eur.$standardDeviation",
                ],
            )
            # Response keys mirror the requested field spec exactly:
            # → {"price_eur.$mean": 5.92, "price_eur.$min": 4.48,
            #    "price_eur.$max": 6.61,
            #    "price_eur.$mean.samples": 19,
            #    "price_eur.$mean.standardDeviation": 0.70, ...}
        """
        body: dict = {
            "from": table,
            "aggregate": aggregate_fields,
        }
        if where is not None:
            body["where"] = where
        return self._request("POST", "/_aggregate", json=body)

    def batch(self, queries: list[dict]) -> list:
        """Run several queries in one HTTP request via `_batch`.

        ``queries`` is a list of query bodies — the same shapes the
        single-endpoint methods send, minus the endpoint routing
        (``from`` / ``where`` / ``search`` / ``predict`` / ``recommend``
        / ``relate`` / ``get`` / ``limit`` / …). Aito runs them in order
        and returns a list of results in the same order.

        Use it to collapse a sequential fan-out of independent reads into
        one round-trip. The win is network latency, not server time: on
        the shared instance a small query is ~2 ms of work but ~100 ms on
        the wire, so N sequential reads otherwise cost N × RTT.

        Note: `_aggregate` is a *separate* endpoint — its ``aggregate``
        field is not a valid batch item (Aito 400s it). Keep aggregates
        as their own `aggregate()` calls; batch the plain reads.

        Example (five household counts, by declared pets, in one call):
            client.batch([
                {"from": "customers", "where": {"pets": p}, "limit": 0}
                for p in ["dog", "cat", "dog cat", "small_animal", "aquarium"]
            ])
            # → [{"total": 1264}, {"total": 894}, ...]
        """
        return self._request("POST", "/_batch", json=queries)

    def evaluate(
        self,
        table: str,
        where: dict,
        predict_field: str,
        *,
        test_n: int = 200,
        seed: int = 0,
        train: dict | None = None,
        test: dict | None = None,
    ) -> dict:
        """Run an `_evaluate` query — accuracy on a held-out test set.

        Each held-out row has its target field hidden, predicted from
        the `where` (which typically reads other fields off the held-out
        row via `$get`), and compared to ground truth. Returns
        ``{"accuracy": float, "baseAccuracy": float, "n": int, ...}``.
        """
        body = self.evaluate_body(
            table, where, predict_field, test_n=test_n, seed=seed,
            train=train, test=test,
        )
        return self._request("POST", "/_evaluate", json=body)

    @staticmethod
    def evaluate_body(
        table: str,
        where: dict,
        predict_field: str,
        *,
        test_n: int = 200,
        seed: int = 0,
        train: dict | None = None,
        test: dict | None = None,
    ) -> dict:
        """The exact `_evaluate` body `evaluate` sends — exposed so a view
        can show the query it actually ran, not a hand-copied lookalike.

        The test rows are a SEEDED RANDOM sample (`$sample`), not the
        first N rows. A positional `testSource.limit` takes the head of
        the table, and our tables are ordered — products grouped by type,
        the monthly panels by time — so the head is not the population.
        Measured on this data: predicting `pet_type` from the first 200
        products scored 0.06 against a baseAccuracy of 0.0, because no
        test row carried the majority class; the same query on a seeded
        sample scores 0.85 against a 0.40 baseline, which matches the
        measured majority share (0.42). The model was fine; the split was
        not. The seed keeps the demo reproducible run to run.

        A time series needs the other split: pass `test` (e.g. the latest
        month) and `train` (everything before it) as propositions, so the
        model never learns from the future it is asked to predict. Given
        `test`, `test_n` and `seed` are not used.
        """
        body: dict = {
            "test": test if test is not None else {"$sample": {"n": test_n, "seed": seed}},
            "evaluate": {
                "from": table,
                "where": where,
                "predict": predict_field,
            },
            "select": ["accuracy", "baseAccuracy", "n"],
        }
        if train is not None:
            body["train"] = train
        return body


def is_read(method: str, path: str) -> bool:
    """True for a request that cannot change data: a GET, or a query endpoint."""
    return method == "GET" or (method == "POST" and path in READ_ENDPOINTS)


def is_env_admin(method: str, path: str) -> bool:
    """Creating a branch (`POST /_envs`) or deleting one (`DELETE /_envs/<name>`)."""
    return (method == "POST" and path == "/_envs") or (method == "DELETE" and path.startswith("/_envs/"))


logger = logging.getLogger("aito.client")

# Above this, a single Aito call is not "a query" any more — it is the
# engine rebuilding a slice it had evicted (cold-slice eviction; warm
# repeats of the same call land in the low hundreds of ms).
_COLD_MS = 1000.0
# Wall minus Aito's own compute: network round-trip plus our overhead.
# The latency pill shows ONLY Aito's number, so without this line a
# multi-second user-visible response looks like a fast query.
_OVERHEAD_MS = 500.0


def _trace_call(path: str, *, aito_ms: float | None, wall_ms: float) -> None:
    """Record where a call's time actually went.

    The pill reports Aito's `x-aitoai-response-time` and discards the
    wall clock, which is the right story to TELL (it is what the engine
    cost) but hides the two things worth diagnosing: a cold slice, and
    time spent outside Aito. Quiet at DEBUG normally; WARNING only when
    a call crosses a threshold, so this stays useful in a live log
    rather than becoming noise to filter out.
    """
    overhead_ms = wall_ms - aito_ms if aito_ms is not None else None
    detail = (
        f"{path} wall={wall_ms:.0f}ms "
        f"aito={'n/a' if aito_ms is None else f'{aito_ms:.0f}ms'} "
        f"overhead={'n/a' if overhead_ms is None else f'{overhead_ms:.0f}ms'}"
    )
    if aito_ms is not None and aito_ms >= _COLD_MS:
        logger.warning("aito call SLOW (cold slice?) %s", detail)
    elif overhead_ms is not None and overhead_ms >= _OVERHEAD_MS:
        logger.warning("aito call overhead dominates (network/backend) %s", detail)
    else:
        logger.debug("aito call %s", detail)
