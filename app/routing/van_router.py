"""
van_router.py

The routing code: a normal "baseline" router, and the van-aware router.

Key idea: a normal route is a list of intersections. To put a cost on a MANEUVER
(like a U-turn), we build a second graph where each road segment is a point and
each possible next segment is a link. The cost on a link is the length of the
next segment plus any penalty for the maneuver.
"""

import networkx as nx

from app.routing.turns import (
    DEFAULT_BUSY_ROAD_EXTRA_PENALTY,
    DEFAULT_U_TURN_PENALTY,
    calculate_u_turn_penalty,
)


def build_turn_graph(
    road_graph,
    base_penalty=DEFAULT_U_TURN_PENALTY,
    busy_extra=DEFAULT_BUSY_ROAD_EXTRA_PENALTY,
):
    """Build the graph of road segments and the maneuvers between them.

    Each point in this graph is a road segment, written (from_node, to_node, key).
    """
    turn_graph = nx.DiGraph()

    for from_node, to_node, key, arriving_segment in road_graph.edges(keys=True, data=True):
        arriving_id = (from_node, to_node, key)

        # Every road segment we could take next, after reaching to_node.
        for _, next_node, next_key, leaving_segment in road_graph.out_edges(
            to_node, keys=True, data=True
        ):
            leaving_id = (to_node, next_node, next_key)

            # Leaving toward the intersection we just came from is a U-turn.
            is_u_turn = next_node == from_node

            penalty = calculate_u_turn_penalty(
                arriving_segment, is_u_turn, base_penalty, busy_extra
            )
            cost = leaving_segment["length"] + penalty
            turn_graph.add_edge(arriving_id, leaving_id, cost=cost)

    return turn_graph


def find_baseline_route(road_graph, points):
    """Normal router: shortest path between each pair of consecutive points, joined up."""
    route = [points[0]]

    for point_a, point_b in zip(points, points[1:]):
        leg = nx.shortest_path(road_graph, point_a, point_b, weight="length")
        route += leg[1:]  # skip the first intersection, it is already in the route

    return route


def segments_arriving_at(road_graph, node):
    """All road segments that end at this intersection."""
    arriving = []

    for previous_node, _, key in road_graph.in_edges(node, keys=True):
        arriving.append((previous_node, node, key))

    return arriving


def add_start_and_end_points(road_graph, turn_graph, start_node, end_node):
    """Return a copy of the turn graph with a START point and an END point attached."""
    working_graph = turn_graph.copy()  # copy so the original is not changed

    # START links to every segment leaving the start intersection.
    for _, next_node, key, segment in road_graph.out_edges(start_node, keys=True, data=True):
        first_segment_id = (start_node, next_node, key)
        working_graph.add_edge("START", first_segment_id, cost=segment["length"])

    # Every segment arriving at the end intersection links to END.
    for previous_node, _, key in road_graph.in_edges(end_node, keys=True):
        last_segment_id = (previous_node, end_node, key)
        working_graph.add_edge(last_segment_id, "END", cost=0)

    return working_graph


def convert_segments_to_nodes(segments):
    """Turn a list of road segments back into a list of intersections."""
    first_from_node = segments[0][0]
    route_nodes = [first_from_node]

    for from_node, to_node, key in segments:
        route_nodes.append(to_node)

    return route_nodes


def find_van_route(road_graph, turn_graph, start_node, stop_nodes, end_node):
    """Cheapest van route that visits the stops in the given order.

    The van's "position" is the road segment it last arrived on, because that
    decides which maneuvers are possible next. At each stop there are several
    roads we could arrive by, so we keep the cheapest way of arriving by each.
    """
    working_graph = add_start_and_end_points(road_graph, turn_graph, start_node, end_node)

    # Maps position -> (total cost so far, path taken so far).
    cheapest_so_far = {"START": (0, ["START"])}

    for stop_node in stop_nodes:
        arrival_options = segments_arriving_at(road_graph, stop_node)
        cheapest_after_stop = {}

        for position, (cost_so_far, path_so_far) in cheapest_so_far.items():
            # Cheapest cost (and path) from here to every segment on the map.
            costs_from_here, paths_from_here = nx.single_source_dijkstra(
                working_graph, position, weight="cost"
            )

            for arrival_segment in arrival_options:
                if arrival_segment not in costs_from_here:
                    continue  # this arrival road cannot be reached from here

                total_cost = cost_so_far + costs_from_here[arrival_segment]

                # Keep only the cheapest way of arriving by this particular road.
                already_have_one = arrival_segment in cheapest_after_stop
                if already_have_one and total_cost >= cheapest_after_stop[arrival_segment][0]:
                    continue

                path_to_arrival = paths_from_here[arrival_segment]
                full_path = path_so_far + path_to_arrival[1:]  # skip duplicate first point
                cheapest_after_stop[arrival_segment] = (total_cost, full_path)

        if not cheapest_after_stop:
            raise nx.NetworkXNoPath("Could not reach one of the stops.")

        cheapest_so_far = cheapest_after_stop

    # Final leg: from wherever we ended up at the last stop to the END point.
    best_total_cost = None
    best_path = None

    for position, (cost_so_far, path_so_far) in cheapest_so_far.items():
        costs_from_here, paths_from_here = nx.single_source_dijkstra(
            working_graph, position, weight="cost"
        )
        if "END" not in costs_from_here:
            continue

        total_cost = cost_so_far + costs_from_here["END"]
        if best_total_cost is None or total_cost < best_total_cost:
            best_total_cost = total_cost
            best_path = path_so_far + paths_from_here["END"][1:]

    if best_path is None:
        raise nx.NetworkXNoPath("Could not reach the end point.")

    segments = best_path[1:-1]  # drop the START and END markers
    return convert_segments_to_nodes(segments)