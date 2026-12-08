"""
sensitivity_building_stops.py

Reruns the 75-building-stop comparison with several U-turn penalties, to show
the trade-off: a bigger penalty removes more U-turns but costs more driving.

Each trip is planned once with the normal planner, then once per penalty with
the van-aware planner, so every penalty is tested on exactly the same trips.
"""

import random
import time

import networkx as nx
import osmnx as ox

from compare_building_stops import (
    NUMBER_OF_STOPS,
    ORDERING_TIME_LIMIT_SECONDS,
    PLACE_NAME,
    keep_largest_connected_area,
    reorder_stops,
)
from multi_stop import GRAPH_FILE, RANDOM_SEED, average, measure_route
from app.routing.stop_ordering import (
    build_distance_matrix,
    build_van_cost_matrix,
    choose_stop_order,
)
from app.routing.stops_on_roads import (
    add_stops_to_graph,
    keep_points_inside_graph,
    load_building_points,
)
from app.routing.turns import find_dead_end_nodes
from app.routing.van_router import build_turn_graph, find_baseline_route, find_van_route

NUMBER_OF_TRIPS = 10
MAX_ATTEMPTS = 30
PENALTIES_TO_TEST = [50, 100, 250, 500, 1000]


def plan_normal_trip(trip_graph, all_points, depot_node, dead_end_nodes):
    """Normal planner: order by plain distance, then plain shortest paths."""
    distance_matrix = build_distance_matrix(trip_graph, all_points)
    distance_order = choose_stop_order(distance_matrix, ORDERING_TIME_LIMIT_SECONDS)
    ordered_stops = reorder_stops(all_points, distance_order)

    route = find_baseline_route(trip_graph, [depot_node] + ordered_stops + [depot_node])
    return measure_route(trip_graph, route, dead_end_nodes)


def plan_van_trip(trip_graph, all_points, depot_node, penalty, dead_end_nodes):
    """Van-aware planner using one particular U-turn penalty."""
    turn_graph = build_turn_graph(trip_graph, base_penalty=penalty, busy_extra=penalty)

    van_matrix = build_van_cost_matrix(trip_graph, turn_graph, all_points)
    van_order = choose_stop_order(van_matrix, ORDERING_TIME_LIMIT_SECONDS)
    ordered_stops = reorder_stops(all_points, van_order)

    route = find_van_route(trip_graph, turn_graph, depot_node, ordered_stops, depot_node)
    return measure_route(trip_graph, route, dead_end_nodes)


def print_results_table(normal_results, van_results_by_penalty):
    normal_distance = average(normal_results, "distance_m")
    normal_u_turns = average(normal_results, "u_turns")

    print(f"\nTrips analysed ({NUMBER_OF_STOPS} building stops each): {len(normal_results)}")
    print(
        f"{'penalty':>10}{'avg distance':>15}{'extra distance':>16}"
        f"{'U-turns':>10}{'U-turns removed':>18}"
    )
    print(
        f"{'normal':>10}{normal_distance:>13.0f} m{'':>16}"
        f"{normal_u_turns:>10.2f}{'':>18}"
    )

    for penalty, results in van_results_by_penalty.items():
        distance = average(results, "distance_m")
        u_turns = average(results, "u_turns")

        extra_distance_percent = (distance - normal_distance) / normal_distance * 100
        u_turns_removed_percent = (normal_u_turns - u_turns) / normal_u_turns * 100

        print(
            f"{penalty:>10}{distance:>13.0f} m{extra_distance_percent:>15.1f}%"
            f"{u_turns:>10.2f}{u_turns_removed_percent:>17.0f}%"
        )


def main():
    road_graph = ox.load_graphml(GRAPH_FILE)
    road_graph = keep_largest_connected_area(road_graph)

    print("Loading buildings...")
    all_building_points = load_building_points(PLACE_NAME)
    building_points = keep_points_inside_graph(all_building_points, road_graph)
    print(f"Buildings available as stops: {len(building_points)}")

    random_generator = random.Random(RANDOM_SEED)
    depot_candidates = list(road_graph.nodes)

    normal_results = []
    van_results_by_penalty = {}
    for penalty in PENALTIES_TO_TEST:
        van_results_by_penalty[penalty] = []

    attempts = 0
    while len(normal_results) < NUMBER_OF_TRIPS and attempts < MAX_ATTEMPTS:
        attempts += 1
        trip_start_time = time.time()

        depot_node = random_generator.choice(depot_candidates)
        chosen_buildings = random_generator.sample(building_points, NUMBER_OF_STOPS)

        try:
            # Build the trip's map once and reuse it for every penalty.
            trip_graph, stop_nodes = add_stops_to_graph(road_graph, chosen_buildings)
            dead_end_nodes = find_dead_end_nodes(trip_graph)
            all_points = [depot_node] + stop_nodes + [depot_node]

            normal_measurement = plan_normal_trip(
                trip_graph, all_points, depot_node, dead_end_nodes
            )

            van_measurements = {}
            for penalty in PENALTIES_TO_TEST:
                van_measurements[penalty] = plan_van_trip(
                    trip_graph, all_points, depot_node, penalty, dead_end_nodes
                )
        except nx.NetworkXNoPath:
            print("Skipped a trip: some point could not be reached.")
            continue

        # Only record a trip once every version of it has succeeded.
        normal_results.append(normal_measurement)
        for penalty in PENALTIES_TO_TEST:
            van_results_by_penalty[penalty].append(van_measurements[penalty])

        seconds_taken = time.time() - trip_start_time
        print(f"Finished trip {len(normal_results)} of {NUMBER_OF_TRIPS} in {seconds_taken:.0f} s")

    print_results_table(normal_results, van_results_by_penalty)


if __name__ == "__main__":
    main()