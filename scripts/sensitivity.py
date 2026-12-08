"""
sensitivity.py

The U-turn penalty is a guess. This script reruns the comparison with several
penalty values to show how much the results depend on that guess.
"""

import random

import networkx as nx
import osmnx as ox

from multi_stop import GRAPH_FILE, average, measure_route, pick_random_trip
from app.routing.turns import find_dead_end_nodes
from app.routing.van_router import build_turn_graph, find_baseline_route, find_van_route

NUMBER_OF_STOPS = 8
SEEDS = [1, 2, 3]
TRIPS_PER_SEED = 15
MAX_ATTEMPTS_PER_SEED = 200
PENALTIES_TO_TEST = [100, 250, 500, 1000]


def trip_is_routable(road_graph, start_node, stop_nodes, end_node):
    """True if every point on the trip can be reached from the one before it."""
    all_points = [start_node] + stop_nodes + [end_node]

    try:
        find_baseline_route(road_graph, all_points)
    except nx.NetworkXNoPath:
        return False

    return True


def make_trips(road_graph):
    """Build the list of trips used for every penalty, skipping unroutable ones."""
    node_list = list(road_graph.nodes)
    trips = []

    for seed in SEEDS:
        random_generator = random.Random(seed)
        trips_found_for_seed = 0
        attempts = 0

        while trips_found_for_seed < TRIPS_PER_SEED and attempts < MAX_ATTEMPTS_PER_SEED:
            attempts += 1
            trip = pick_random_trip(node_list, NUMBER_OF_STOPS, random_generator)
            start_node, stop_nodes, end_node = trip

            if trip_is_routable(road_graph, start_node, stop_nodes, end_node):
                trips.append(trip)
                trips_found_for_seed += 1

    return trips


def main():
    road_graph = ox.load_graphml(GRAPH_FILE)
    dead_end_nodes = find_dead_end_nodes(road_graph)
    trips = make_trips(road_graph)

    # The baseline does not depend on the penalty, so measure it once.
    baseline_results = []
    for start_node, stop_nodes, end_node in trips:
        all_points = [start_node] + stop_nodes + [end_node]
        baseline_route = find_baseline_route(road_graph, all_points)
        baseline_results.append(measure_route(road_graph, baseline_route, dead_end_nodes))

    print(f"Trips: {len(trips)} (up to {TRIPS_PER_SEED} from each of {len(SEEDS)} seeds)")
    print(f"{'penalty':>10}{'avg distance':>15}{'avoidable U-turns':>20}")
    print(
        f"{'baseline':>10}{average(baseline_results, 'distance_m'):>13.0f} m"
        f"{average(baseline_results, 'avoidable_u_turns'):>20.2f}"
    )

    for penalty in PENALTIES_TO_TEST:
        # Rebuild the turn graph so it uses this penalty value.
        turn_graph = build_turn_graph(road_graph, base_penalty=penalty, busy_extra=penalty)

        van_results = []
        for start_node, stop_nodes, end_node in trips:
            van_route = find_van_route(road_graph, turn_graph, start_node, stop_nodes, end_node)
            van_results.append(measure_route(road_graph, van_route, dead_end_nodes))

        print(
            f"{penalty:>10}{average(van_results, 'distance_m'):>13.0f} m"
            f"{average(van_results, 'avoidable_u_turns'):>20.2f}"
        )


if __name__ == "__main__":
    main()