"""
Tests for the U-turn logic: what counts as a U-turn, what it costs,
and how the road-segment graph charges for it.
"""

import networkx as nx

from app.routing.turns import (
    DEFAULT_BUSY_ROAD_EXTRA_PENALTY,
    DEFAULT_U_TURN_PENALTY,
    calculate_u_turn_penalty,
    count_u_turns,
    find_dead_end_nodes,
    find_u_turn_nodes,
)
from app.routing.van_router import build_turn_graph


def add_two_way_road(road_graph, node_a, node_b, length=100):
    """Helper: add a two-way street as two one-way segments."""
    road_graph.add_edge(node_a, node_b, length=length, highway="residential")
    road_graph.add_edge(node_b, node_a, length=length, highway="residential")


# ---------- Finding U-turns on a route ----------


def test_straight_route_has_no_u_turns():
    route = ["A", "B", "C", "D"]
    assert count_u_turns(route) == 0


def test_going_back_the_way_you_came_is_a_u_turn():
    route = ["A", "B", "A"]
    assert count_u_turns(route) == 1


def test_u_turn_is_reported_at_the_right_intersection():
    # We reach C, then go back to B. The reversal happens at C.
    route = ["A", "B", "C", "B", "D"]
    assert find_u_turn_nodes(route) == ["C"]


def test_two_u_turns_are_both_counted():
    route = ["A", "B", "A", "B"]
    assert count_u_turns(route) == 2


# ---------- The penalty ----------


def test_ordinary_turn_costs_nothing():
    quiet_road = {"highway": "residential"}
    assert calculate_u_turn_penalty(quiet_road, is_u_turn=False) == 0


def test_u_turn_on_a_quiet_road_costs_the_base_penalty():
    quiet_road = {"highway": "residential"}
    assert calculate_u_turn_penalty(quiet_road, is_u_turn=True) == DEFAULT_U_TURN_PENALTY


def test_u_turn_on_a_busy_road_costs_extra():
    busy_road = {"highway": "primary"}
    expected = DEFAULT_U_TURN_PENALTY + DEFAULT_BUSY_ROAD_EXTRA_PENALTY
    assert calculate_u_turn_penalty(busy_road, is_u_turn=True) == expected


def test_custom_penalty_values_are_used():
    busy_road = {"highway": "secondary"}
    penalty = calculate_u_turn_penalty(
        busy_road, is_u_turn=True, base_penalty=100, busy_road_extra=50
    )
    assert penalty == 150


def test_road_type_stored_as_a_list_uses_the_first_value():
    # OpenStreetMap sometimes gives a list of road types for one segment.
    road_with_two_types = {"highway": ["primary", "residential"]}
    expected = DEFAULT_U_TURN_PENALTY + DEFAULT_BUSY_ROAD_EXTRA_PENALTY
    assert calculate_u_turn_penalty(road_with_two_types, is_u_turn=True) == expected


# ---------- The graph of road segments ----------


def test_turn_graph_charges_the_penalty_for_reversing():
    road_graph = nx.MultiDiGraph()
    add_two_way_road(road_graph, "A", "B", length=100)

    turn_graph = build_turn_graph(road_graph, base_penalty=500, busy_extra=500)

    # Arrive on A->B, then leave on B->A: that is a U-turn.
    cost = turn_graph[("A", "B", 0)][("B", "A", 0)]["cost"]
    assert cost == 100 + 500


def test_turn_graph_charges_only_length_for_continuing_on():
    road_graph = nx.MultiDiGraph()
    road_graph.add_edge("A", "B", length=100, highway="residential")
    road_graph.add_edge("B", "C", length=80, highway="residential")

    turn_graph = build_turn_graph(road_graph, base_penalty=500, busy_extra=500)

    # Arrive on A->B, then leave on B->C: not a U-turn, so no penalty.
    cost = turn_graph[("A", "B", 0)][("B", "C", 0)]["cost"]
    assert cost == 80


# ---------- Dead ends ----------


def test_dead_end_detection_finds_the_tip_of_a_spur():
    # A square of streets (1-2-3-4) with a short dead-end spur (4-5).
    road_graph = nx.MultiDiGraph()
    add_two_way_road(road_graph, 1, 2)
    add_two_way_road(road_graph, 2, 3)
    add_two_way_road(road_graph, 3, 4)
    add_two_way_road(road_graph, 4, 1)
    add_two_way_road(road_graph, 4, 5)

    assert find_dead_end_nodes(road_graph) == {5}