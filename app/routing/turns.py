"""
turns.py

Helpers for the things a van driver cares about: U-turns and dead ends.
  - what counts as a U-turn
  - how much a U-turn "costs" (the penalty)
  - how to count U-turns on a finished route
"""

import networkx as nx

# OpenStreetMap labels every road with a "highway" type.
# These are the types we treat as busy roads.
BUSY_ROAD_TYPES = {"primary", "secondary", "tertiary", "trunk"}

# Penalties are measured in "metres of extra driving".
# A penalty of 500 means: the router will drive up to 500 m further
# to avoid making one U-turn.
DEFAULT_U_TURN_PENALTY = 500

# Added on top of the base penalty when the U-turn happens on a busy road.
DEFAULT_BUSY_ROAD_EXTRA_PENALTY = 500


def first_value(tag_value):
    """OpenStreetMap tags can hold one value or a list of values. Return one value."""
    if isinstance(tag_value, list):
        return tag_value[0]
    return tag_value


def is_busy_road(road_segment):
    """True if this road segment is one of the busy road types.

    road_segment is the dictionary of information stored on one edge of the map.
    """
    road_type = first_value(road_segment.get("highway"))
    return road_type in BUSY_ROAD_TYPES


def calculate_u_turn_penalty(
    arriving_segment,
    is_u_turn,
    base_penalty=DEFAULT_U_TURN_PENALTY,
    busy_road_extra=DEFAULT_BUSY_ROAD_EXTRA_PENALTY,
):
    """Extra cost of one maneuver. Only U-turns cost anything; ordinary turns are free."""
    if not is_u_turn:
        return 0

    penalty = base_penalty
    if is_busy_road(arriving_segment):
        penalty += busy_road_extra
    return penalty


def find_u_turn_nodes(route):
    """Return the intersections where a route reverses direction.

    A route is a list of intersections. A U-turn is when the next intersection
    is the same one we just came from.
    """
    u_turn_nodes = []

    for previous_node, current_node, next_node in zip(route, route[1:], route[2:]):
        went_back_the_way_we_came = next_node == previous_node
        if went_back_the_way_we_came:
            u_turn_nodes.append(current_node)

    return u_turn_nodes


def count_u_turns(route):
    """How many U-turns a route contains."""
    return len(find_u_turn_nodes(route))


def find_dead_end_nodes(road_graph):
    """Return the intersections that connect to only one neighbour.

    These are the tips of dead-end streets. A van that goes in has to reverse
    out, so U-turns there cannot be avoided.
    """
    dead_end_nodes = set()

    for node in road_graph.nodes:
        neighbours = set(road_graph.successors(node)) | set(road_graph.predecessors(node))
        if len(neighbours) == 1:
            dead_end_nodes.add(node)

    return dead_end_nodes


def count_avoidable_u_turns(route, dead_end_nodes):
    """Count U-turns that do NOT happen at a dead end (a better route could avoid these)."""
    avoidable_count = 0

    for u_turn_node in find_u_turn_nodes(route):
        if u_turn_node not in dead_end_nodes:
            avoidable_count += 1

    return avoidable_count


def route_length(road_graph, route):
    """Total length of a route in metres."""
    return nx.path_weight(road_graph, route, weight="length")