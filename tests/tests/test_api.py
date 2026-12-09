"""
Tests for the web service. None of these need the real road map file, so they
can run anywhere, including on GitHub later.
"""

import networkx as nx
from fastapi.testclient import TestClient

from app.main import app

# Created without a "with" block, so the server's start-up step (which loads
# the real map file) is not run. These tests use a tiny made-up map instead.
client = TestClient(app)

VALID_LOCATION = {"latitude": 49.268, "longitude": -123.155}


def make_tiny_map():
    """A made-up map with two intersections, just big enough for tests.

    The locations used in these tests all fall inside the box it covers.
    """
    road_graph = nx.MultiDiGraph()
    road_graph.add_node("A", x=-123.16, y=49.26)
    road_graph.add_node("B", x=-123.15, y=49.27)
    road_graph.add_edge("A", "B", length=100, highway="residential")
    road_graph.add_edge("B", "A", length=100, highway="residential")
    return road_graph


# ---------- The health check ----------


def test_health_endpoint_says_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# ---------- Requests that should be rejected ----------


def test_latitude_out_of_range_is_rejected():
    request_body = {
        "depot": {"latitude": 200, "longitude": -123.155},
        "stops": [VALID_LOCATION],
    }

    response = client.post("/routes", json=request_body)

    assert response.status_code == 422


def test_empty_stop_list_is_rejected():
    request_body = {"depot": VALID_LOCATION, "stops": []}

    response = client.post("/routes", json=request_body)

    assert response.status_code == 422


def test_missing_depot_is_rejected():
    request_body = {"stops": [VALID_LOCATION]}

    response = client.post("/routes", json=request_body)

    assert response.status_code == 422


def test_location_outside_the_map_is_rejected(monkeypatch):
    # Give the app the tiny map for the length of this test only.
    monkeypatch.setattr(app.state, "road_graph", make_tiny_map(), raising=False)

    far_away_location = {"latitude": 40.0, "longitude": -100.0}
    request_body = {"depot": far_away_location, "stops": [far_away_location]}

    response = client.post("/routes", json=request_body)

    assert response.status_code == 422
    assert "outside" in response.json()["detail"]


# ---------- A valid request ----------


def test_valid_request_returns_the_planners_answer(monkeypatch):
    monkeypatch.setattr(app.state, "road_graph", make_tiny_map(), raising=False)

    # Replace the real planner with a fake one that records what it was given
    # and returns a fixed answer. This tests the service without running OR-Tools.
    planner_calls = []

    def fake_planner(road_graph, depot, stops):
        planner_calls.append((depot, stops))
        return {"visiting_order": [1, 0], "distance_m": 1234.5, "u_turns": 0}

    monkeypatch.setattr("app.main.plan_van_route", fake_planner)

    request_body = {
        "depot": VALID_LOCATION,
        "stops": [
            VALID_LOCATION,
            {"latitude": 49.265, "longitude": -123.152},
        ],
    }

    response = client.post("/routes", json=request_body)

    assert response.status_code == 200
    assert response.json() == {
        "visiting_order": [1, 0],
        "distance_m": 1234.5,
        "u_turns": 0,
    }

    # The planner expects (longitude, latitude), the reverse of how people
    # usually say it. Check that the service swapped them correctly.
    depot_received, stops_received = planner_calls[0]
    assert depot_received == (-123.155, 49.268)
    assert stops_received[1] == (-123.152, 49.265)