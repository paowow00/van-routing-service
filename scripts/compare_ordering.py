"""
compare_ordering.py

Compares four ways of planning the same multi-stop trips:
  1. Baseline routing, random stop order
  2. Baseline routing, stops ordered for shortest distance (a normal planner)
  3. Van-aware routing, random stop order
  4. Van-aware routing, stops ordered for lowest van cost

The fair comparison for this project is 2 versus 4.
"""

import random

import networkx as nx
import osmnx as ox

from multi_stop import (
    GRAPH_FILE,
    NUMBER_OF_STOPS,
    RANDOM_SEED,
    average,
    count_trips_with,
    measure_route,
    pick_random_trip,
)
from app.routing.stop_ordering import (
    build_distance_matrix,
    build_van_cost_matrix,
    choose_stop_order,
)
from app.routing.turns import find_dead_end_nodes
from app.routing.van_router import build_turn_graph, find_baseline_route, find_van_route

NUMBER_OF_TRIPS = 30
MAX_ATTEMPTS = 300


def reorder_stops(all_points, stop_order):
    """Turn a list of table positions into the stops themselves, in that order."""
    return [all_points[position] for position in stop_order]


def print_results_table(labelled_results):
    trip_count = len(labelled_results[0][1])
    print(f"Trips analysed ({NUMBER_OF_STOPS} stops each): {trip_count}")
    print(
        f"{'':<34}{'avg distance':>14}{'U-turns':>9}"
        f"{'avoidable':>11}{'trips w/ avoidable':>20}"
    )

    for label, results in labelled_results:
        print(
            f"{label:<34}{average(results, 'distance_m'):>12.0f} m"
            f"{average(results, 'u_turns'):>9.2f}"
            f"{average(results, 'avoidable_u_turns'):>11.2f}"
            f"{count_trips_with(results, 'avoidable_u_turns'):>15} of {trip_count}"
        )


def main():
    road_graph = ox.load_graphml(GRAPH_FILE)
    turn_graph = build_turn_graph(road_graph)
    dead_end_nodes = find_dead_end_nodes(road_graph)

    random_generator = random.Random(RANDOM_SEED)
    node_list = list(road_graph.nodes)

    baseline_random = []
    baseline_ordered = []
    van_random = []
    van_ordered = []
    attempts = 0

    while len(baseline_random) < NUMBER_OF_TRIPS and attempts < MAX_ATTEMPTS:
        attempts += 1
        start_node, stop_nodes, end_node = pick_random_trip(
            node_list, NUMBER_OF_STOPS, random_generator
        )
        all_points = [start_node] + stop_nodes + [end_node]

        try:
            # 1. Baseline routing, random order.
            route_1 = find_baseline_route(road_graph, all_points)

            # 2. Baseline routing, order chosen for shortest total distance.
            distance_matrix = build_distance_matrix(road_graph, all_points)
            distance_order = choose_stop_order(distance_matrix)
            distance_ordered_stops = reorder_stops(all_points, distance_order)
            route_2 = find_baseline_route(
                road_graph, [start_node] + distance_ordered_stops + [end_node]
            )

            # 3. Van-aware routing, random order.
            route_3 = find_van_route(road_graph, turn_graph, start_node, stop_nodes, end_node)

            # 4. Van-aware routing, order chosen using van-aware costs.
            van_matrix = build_van_cost_matrix(road_graph, turn_graph, all_points)
            van_order = choose_stop_order(van_matrix)
            van_ordered_stops = reorder_stops(all_points, van_order)
            route_4 = find_van_route(
                road_graph, turn_graph, start_node, van_ordered_stops, end_node
            )
        except nx.NetworkXNoPath:
            continue  # skip trips where some point cannot be reached

        baseline_random.append(measure_route(road_graph, route_1, dead_end_nodes))
        baseline_ordered.append(measure_route(road_graph, route_2, dead_end_nodes))
        van_random.append(measure_route(road_graph, route_3, dead_end_nodes))
        van_ordered.append(measure_route(road_graph, route_4, dead_end_nodes))

    print_results_table(
        [
            ("1. Baseline, random order", baseline_random),
            ("2. Baseline, distance-ordered", baseline_ordered),
            ("3. Van-aware, random order", van_random),
            ("4. Van-aware, van-ordered", van_ordered),
        ]
    )


if __name__ == "__main__":
    main()