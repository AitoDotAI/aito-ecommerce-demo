"""The booking API (booking_demo/routes.py): a labelled recording when the engine is down, never an empty page."""

import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from booking_demo import routes
from tests.test_booking_service import FakeAito

QUERY = "people=100&city=Bangalore&month=10&kind=conference"


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(routes, "RECORDED", tmp_path / "recorded_run.json")
    app = FastAPI()
    app.include_router(routes.router)
    return TestClient(app)


def test_the_venues_answer_comes_from_the_engine_and_is_not_marked_recorded(client, monkeypatch):
    monkeypatch.setattr(routes, "make_client", lambda: FakeAito({"v001": 0.4}, {"v001": 200}))

    body = client.get(f"/api/booking/venues?{QUERY}").json()

    assert body["recorded"] is False and body["ranked"][0]["venue_id"] == "v001"


def test_an_unreachable_engine_serves_the_recorded_run_labelled_as_recorded(client, monkeypatch):
    class Down:
        def batch(self, queries): raise httpx.ConnectError("engine down")
    monkeypatch.setattr(routes, "make_client", lambda: Down())
    routes.RECORDED.write_text(json.dumps({"venues": {"ranked": [], "not_enough_history": [], "in_city": 8, "fit": 0}}))

    body = client.get(f"/api/booking/venues?{QUERY}").json()

    assert body["recorded"] is True and body["in_city"] == 8


def test_an_unreachable_engine_without_a_recording_says_so_with_503(client, monkeypatch):
    class Down:
        def batch(self, queries): raise httpx.ConnectError("engine down")
    monkeypatch.setattr(routes, "make_client", lambda: Down())

    assert client.get(f"/api/booking/venues?{QUERY}").status_code == 503


def test_the_client_refuses_a_host_that_is_not_a_local_engine(monkeypatch):
    monkeypatch.setenv("BOOKING_AITO_API_URL", "https://shared.aito.ai")

    with pytest.raises(SystemExit):
        routes.make_client()
