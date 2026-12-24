"""The KPI API (td-20261222084704024462; CPO 23.12, option H): the same `kpi_answers` functions the dashboard uses, served read-only so the agent tool
(aito-agent-frame) calls them over HTTP instead of importing the app. GET only, versioned in the path (/api/kpi/v1/...), every answer with its kind.

Errors are bodies of their own, never a 200 with a partial figure:
  400 {"error": {"code": "choice", ...}}  a KPI or segment that is not one of the choices; the message lists them (the tool hands it to the model)
  503 {"error": {"code": "read", ...}}    a read that came back short
  502 {"error": {"code": "engine", ...}}  the engine failed; its class and status only, never its body (an engine body can echo customer ids)
"""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from src import kpi_answers as ka
from src.aito_client import AitoError

PREFIX = "/api/kpi/v1"


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


def _answer(build: Callable[[], dict]):
    try:
        return build()
    except ka.KpiChoiceError as exc:
        return _error(400, "choice", str(exc))
    except ka.KpiReadError as exc:
        return _error(503, "read", str(exc))
    except AitoError as exc:
        status = getattr(exc, "status_code", None)
        return _error(502, "engine", f"the data could not be read ({type(exc).__name__}{f', status {status}' if status else ''})")


def _segment(segment: str | None) -> dict | None:
    """`field:value` → {field: value}; a field with no value is refused, not guessed."""
    if not segment:
        return None
    field, sep, value = segment.partition(":")
    if not sep or not field or not value:
        raise ka.KpiChoiceError(f"segment {segment!r} is not field:value (fields: {', '.join(ka.SEGMENT_FIELDS)})")
    return {field: value}


def make_router(query_factory: Callable[[], ka.Query], page: int = ka.PAGE, client_factory: Callable[[], object] | None = None) -> APIRouter:
    """The routes over `query_factory()`, the injected `query(op, body)` (the app's read-only Aito client in production, a fake in tests), and
    `client_factory()`, the app's AitoClient for the answers that reuse this repo's modules as they are (drivers)."""
    router = APIRouter(prefix=PREFIX)

    @router.get("/choices")
    def choices():
        return _answer(lambda: ka.kpis(query_factory()))

    @router.get("/series")
    def series(kpi: str = "", segment: str | None = None):
        return _answer(lambda: ka.kpi_series(query_factory(), kpi, _segment(segment), page))

    @router.get("/drivers")
    def drivers(kpi: str = "", segment: str | None = None, top: int = 3):
        if client_factory is None:
            return _error(503, "read", "drivers need the app's Aito client, which this server was not given")
        return _answer(lambda: ka.drivers(client_factory(), kpi, _segment(segment), top))

    @router.get("/forecast")
    def forecast(kpi: str = "", segment: str | None = None):
        if client_factory is None:
            return _error(503, "read", "the forecast needs the app's Aito client, which this server was not given")
        return _answer(lambda: ka.forecast(client_factory(), kpi, _segment(segment), query=query_factory()))

    @router.get("/actions")
    def actions(kpi: str = "", segment: str | None = None, top: int = 3):
        if client_factory is None:
            return _error(503, "read", "the actions need the app's Aito client, which this server was not given")
        return _answer(lambda: ka.actions(client_factory(), kpi, _segment(segment), top))

    @router.get("/why-moved")
    def why_moved(kpi: str = "", month: str = "", segment: str | None = None, top: int = 3):
        return _answer(lambda: ka.why_moved(query_factory(), kpi, month, _segment(segment), top, page))

    return router
