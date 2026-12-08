"""
planner.py

The one function the service calls: given a road map, a depot and a list of
stops (as coordinates), plan the van-aware route and report what happened.
"""

import networkx as nx
import osmnx as ox

from app.routing.stop_ordering import build_van_cost_matrix, choose_stop_order
from app.routing.stops_on_roads import add_stops_to_graph
from app.routing.turns import count_u_turns, route_length
from app.routing.van_router import build_turn_graph, find_van_route

ORDERING_TIME_LIMIT_SECONDS = 5


def load_road_map(graph_file):
    """Load the saved road map and keep only the part where every intersection
    can reach every other one (so no stop ends up in a sealed-off pocket)."""
    road_graph = ox.load_graphml(graph_file)

    connected_groups = nx.strongly_connected_components(road_graph)
    largest_group = max(connected_groups, key=len)

    return road_graph.subgraph(largest_group).copy()


def plan_van_route(road_graph, depot, stops):
    """Plan a van-aware route that starts and ends at the depot.

    depot is a (longitude, latitude) pair.
    stops is a list of (longitude, latitude) pairs.

    Returns a dictionary with:
      visiting_order: the stops' positions in the request, in the order to visit them
      distance_m:     total driving distance in metres
      u_turns:        how many U-turns the route contains
    """
    # Place the depot and every stop on the map as nodes. The depot comes first.
    points_to_place = [depot] + stops
    trip_graph, placed_nodes = add_stops_to_graph(road_graph, points_to_place)

    depot_node = placed_nodes[0]
    stop_nodes = placed_nodes[1:]

    # Position 0 is the start and the last position is the end (both the depot).
    all_points = [depot_node] + stop_nodes + [depot_node]

    # Choose the order using van-aware costs, then drive it.
    turn_graph = build_turn_graph(trip_graph)
    cost_table = build_van_cost_matrix(trip_graph, turn_graph, all_points)
    visiting_positions = choose_stop_order(cost_table, ORDERING_TIME_LIMIT_SECONDS)

    ordered_stop_nodes = []
    for position in visiting_positions:
        ordered_stop_nodes.append(all_points[position])

    route = find_van_route(
        trip_graph, turn_graph, depot_node, ordered_stop_nodes, depot_node
    )

    # Position 1 in the table is the first stop in the request, which is index 0.
    visiting_order = []
    for position in visiting_positions:
        visiting_order.append(position - 1)

    return {
        "visiting_order": visiting_order,
        "distance_m": route_length(trip_graph, route),
        "u_turns": count_u_turns(route),
    }