"""
compare_building_stops.py

Plans trips whose stops are building locations (not intersections), then compares:
  A. Normal planner: stops ordered for shortest distance, plain shortest paths
  B. Van-aware routing only: the same stop order as A, routed with U-turn penalties
  C. Full van-aware planner: stops ordered using van costs, van-aware routing

Every trip starts and ends at one depot.
"""

import random
import time

import networkx as nx
import osmnx as ox

from multi_stop import (
    GRAPH_FILE,
    RANDOM_SEED,
    average,
    count_trips_with,
    measure_route,
)
from stop_ordering import (
    build_distance_matrix,
    build_van_cost_matrix,
    choose_stop_order,
)
from stops_on_roads import (
    add_stops_to_graph,
    keep_points_inside_graph,
    load_building_points,
)
from turns import find_dead_end_nodes
from van_router import build_turn_graph, find_baseline_route, find_van_route

# This must be the same place name you used when you first downloaded the map.
PLACE_NAME = "Kitsilano, Vancouver, British Columbia, Canada"

NUMBER_OF_STOPS = 75
NUMBER_OF_TRIPS = 5
MAX_ATTEMPTS = 20
ORDERING_TIME_LIMIT_SECONDS = 5  # how long OR-Tools may search for a good order


def keep_largest_connected_area(road_graph):
    """Keep only the part of the map where every intersection can reach every other.

    Some pockets (for example, ones sealed off by one-way streets) can't be
    driven into and out of. A stop there would make a trip impossible.
    """
    connected_groups = nx.strongly_connected_components(road_graph)
    largest_group = max(connected_groups, key=len)
    return road_graph.subgraph(largest_group).copy()


def reorder_stops(all_points, stop_order):
    """Turn positions in the cost table into the stops themselves, in that order."""
    ordered_stops = []
    for position in stop_order:
        ordered_stops.append(all_points[position])
    return ordered_stops


def plan_one_trip(road_graph, depot_node, building_points):
    """Plan one trip all three ways. Returns the measurements for A, B and C."""
    # Add this trip's buildings to the map as stop nodes.
    trip_graph, stop_nodes = add_stops_to_graph(road_graph, building_points)
    turn_graph = build_turn_graph(trip_graph)
    dead_end_nodes = find_dead_end_nodes(trip_graph)

    # Position 0 is the start and the last position is the end (both the depot).
    all_points = [depot_node] + stop_nodes + [depot_node]

    # A. Normal planner: order by plain distance, then plain shortest paths.
    distance_matrix = build_distance_matrix(trip_graph, all_points)
    distance_order = choose_stop_order(distance_matrix, ORDERING_TIME_LIMIT_SECONDS)
    distance_ordered_stops = reorder_stops(all_points, distance_order)
    route_a = find_baseline_route(
        trip_graph, [depot_node] + distance_ordered_stops + [depot_node]
    )

    # B. The same stop order, but routed with U-turn penalties.
    route_b = find_van_route(
        trip_graph, turn_graph, depot_node, distance_ordered_stops, depot_node
    )

    # C. Order the stops using van-aware costs, then route with U-turn penalties.
    van_matrix = build_van_cost_matrix(trip_graph, turn_graph, all_points)
    van_order = choose_stop_order(van_matrix, ORDERING_TIME_LIMIT_SECONDS)
    van_ordered_stops = reorder_stops(all_points, van_order)
    route_c = find_van_route(
        trip_graph, turn_graph, depot_node, van_ordered_stops, depot_node
    )

    return (
        measure_route(trip_graph, route_a, dead_end_nodes),
        measure_route(trip_graph, route_b, dead_end_nodes),
        measure_route(trip_graph, route_c, dead_end_nodes),
    )


def print_results_table(labelled_results):
    trip_count = len(labelled_results[0][1])
    print(f"\nTrips analysed ({NUMBER_OF_STOPS} building stops each): {trip_count}")
    print(
        f"{'':<36}{'avg distance':>14}{'U-turns':>9}"
        f"{'avoidable':>11}{'trips w/ avoidable':>20}"
    )

    for label, results in labelled_results:
        print(
            f"{label:<36}{average(results, 'distance_m'):>12.0f} m"
            f"{average(results, 'u_turns'):>9.2f}"
            f"{average(results, 'avoidable_u_turns'):>11.2f}"
            f"{count_trips_with(results, 'avoidable_u_turns'):>15} of {trip_count}"
        )


def main():
    road_graph = ox.load_graphml(GRAPH_FILE)
    road_graph = keep_largest_connected_area(road_graph)

    print("Loading buildings (the first run downloads them and can take a minute)...")
    all_building_points = load_building_points(PLACE_NAME)
    building_points = keep_points_inside_graph(all_building_points, road_graph)
    print(f"Buildings available as stops: {len(building_points)}")

    if len(building_points) < NUMBER_OF_STOPS:
        raise SystemExit("Not enough buildings for that many stops. Lower NUMBER_OF_STOPS.")

    random_generator = random.Random(RANDOM_SEED)
    depot_candidates = list(road_graph.nodes)

    results_a = []
    results_b = []
    results_c = []
    attempts = 0

    while len(results_a) < NUMBER_OF_TRIPS and attempts < MAX_ATTEMPTS:
        attempts += 1
        trip_start_time = time.time()

        depot_node = random_generator.choice(depot_candidates)
        chosen_buildings = random_generator.sample(building_points, NUMBER_OF_STOPS)

        try:
            measurements_a, measurements_b, measurements_c = plan_one_trip(
                road_graph, depot_node, chosen_buildings
            )
        except nx.NetworkXNoPath:
            print("Skipped a trip: some point could not be reached.")
            continue

        results_a.append(measurements_a)
        results_b.append(measurements_b)
        results_c.append(measurements_c)

        seconds_taken = time.time() - trip_start_time
        print(f"Finished trip {len(results_a)} of {NUMBER_OF_TRIPS} in {seconds_taken:.0f} s")

    print_results_table(
        [
            ("A. Normal planner", results_a),
            ("B. Van-aware routing, same order", results_b),
            ("C. Full van-aware planner", results_c),
        ]
    )


if __name__ == "__main__":
    main()