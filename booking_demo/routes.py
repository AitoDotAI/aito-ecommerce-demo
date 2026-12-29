"""The booking page's API (ADR 0066): two GETs, a local engine only, and a recorded run when the engine is unreachable."""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException

from booking_demo.load import require_local
from booking_demo.service import extras_for, venues_for
from src.aito_client import AitoClient, AitoError
from src.config import Config

RECORDED = Path(__file__).resolve().parent / "recorded_run.json"
router = APIRouter()


def make_client() -> AitoClient:
    url = os.environ.get("BOOKING_AITO_API_URL", "http://127.0.0.1:9031")
    require_local(url)
    return AitoClient(Config(aito_api_url=url, aito_api_key=os.environ.get("BOOKING_AITO_API_KEY", "local"), public_demo=False))


def _request(people: int, city: str, month: int, kind: str, buyer: str, budget: int, lead: int, origin: str) -> dict:
    return {"group_size": people, "city": city, "month": month, "event_kind": kind, "buyer_type": buyer,
            "budget_per_head": budget, "lead_days": lead, "origin": origin}


def _recorded(key: str) -> dict:
    """The last recorded run, labelled; a missing recording is an error, not an empty page."""
    if not RECORDED.exists():
        raise HTTPException(503, "The engine is unreachable and no recorded run exists (run `uv run python -m booking_demo.record`).")
    return {**json.loads(RECORDED.read_text())[key], "recorded": True}


@router.get("/api/booking/venues")
def venues(people: int, city: str, month: int, kind: str, buyer: str = "corporate", budget: int = 120, lead: int = 90, origin: str = "domestic") -> dict:
    try:
        return {**venues_for(make_client(), _request(people, city, month, kind, buyer, budget, lead, origin)), "recorded": False}
    except (httpx.TransportError, AitoError):
        return _recorded("venues")


@router.get("/api/booking/extras")
def extras(venue: str, people: int, city: str, month: int, kind: str, buyer: str = "corporate", budget: int = 120, lead: int = 90, origin: str = "domestic") -> dict:
    client = make_client()
    try:
        row = client.batch([{"from": "venues", "where": {"venue_id": venue}, "limit": 1}])[0]["hits"]
        if not row:
            raise HTTPException(404, f"No venue {venue!r}")
        return {**extras_for(client, _request(people, city, month, kind, buyer, budget, lead, origin), row[0]), "recorded": False}
    except (httpx.TransportError, AitoError):
        return _recorded("extras")
