"""
multi_stop.py

Compares the baseline router with the van-aware router on random trips that
each have several stops. Prints one results table.
"""

import random

import networkx as nx
import osmnx as ox

from app.routing.turns import (
    count_avoidable_u_turns,
    count_u_turns,
    find_dead_end_nodes,
    route_length,
)
from app.routing.van_router import build_turn_graph, find_baseline_route, find_van_route

GRAPH_FILE = "data/neighbourhood.graphml"
NUMBER_OF_STOPS = 8
NUMBER_OF_TRIPS = 50
MAX_ATTEMPTS = 500
RANDOM_SEED = 42  # fixed so the "random" trips are the same every run


def pick_random_trip(node_list, number_of_stops, random_generator):
    """Pick a random start, some stops, and an end from the map's intersections."""
    picks = random_generator.sample(node_list, number_of_stops + 2)
    start_node = picks[0]
    stop_nodes = picks[1:-1]
    end_node = picks[-1]
    return start_node, stop_nodes, end_node


def measure_route(road_graph, route, dead_end_nodes):
    """Collect the numbers we compare for one route."""
    return {
        "distance_m": route_length(road_graph, route),
        "u_turns": count_u_turns(route),
        "avoidable_u_turns": count_avoidable_u_turns(route, dead_end_nodes),
    }


def average(results, key):
    """Average of one measurement across a list of trip results."""
    total = 0
    for result in results:
        total += result[key]
    return total / len(results)


def count_trips_with(results, key):
    """How many trips have at least one of this measurement."""
    trip_count = 0
    for result in results:
        if result[key] > 0:
            trip_count += 1
    return trip_count


def print_results_table(baseline_results, van_results):
    trip_count = len(baseline_results)
    print(f"Trips analysed ({NUMBER_OF_STOPS} stops each): {trip_count}")
    print(
        f"{'':<12}{'avg distance':>14}{'U-turns':>10}"
        f"{'avoidable':>11}{'trips w/ avoidable':>22}"
    )

    for label, results in [("Baseline", baseline_results), ("Van-aware", van_results)]:
        average_distance = average(results, "distance_m")
        average_u_turns = average(results, "u_turns")
        average_avoidable = average(results, "avoidable_u_turns")
        trips_with_avoidable = count_trips_with(results, "avoidable_u_turns")

        print(
            f"{label:<12}{average_distance:>12.0f} m{average_u_turns:>10.2f}"
            f"{average_avoidable:>11.2f}{trips_with_avoidable:>17} of {trip_count}"
        )


def main():
    road_graph = ox.load_graphml(GRAPH_FILE)
    turn_graph = build_turn_graph(road_graph)
    dead_end_nodes = find_dead_end_nodes(road_graph)

    random_generator = random.Random(RANDOM_SEED)
    node_list = list(road_graph.nodes)

    baseline_results = []
    van_results = []
    attempts = 0

    while len(baseline_results) < NUMBER_OF_TRIPS and attempts < MAX_ATTEMPTS:
        attempts += 1
        start_node, stop_nodes, end_node = pick_random_trip(
            node_list, NUMBER_OF_STOPS, random_generator
        )
        all_points = [start_node] + stop_nodes + [end_node]

        try:
            baseline_route = find_baseline_route(road_graph, all_points)
            van_route = find_van_route(road_graph, turn_graph, start_node, stop_nodes, end_node)
        except nx.NetworkXNoPath:
            continue  # skip trips where some point cannot be reached

        baseline_results.append(measure_route(road_graph, baseline_route, dead_end_nodes))
        van_results.append(measure_route(road_graph, van_route, dead_end_nodes))

    print_results_table(baseline_results, van_results)


if __name__ == "__main__":
    main()