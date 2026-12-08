"""
stop_ordering.py

Chooses the order to visit stops, using Google's OR-Tools solver.

Two kinds of cost tables can be built:
  - a plain distance table (what a normal route planner uses)
  - a van-aware table (includes U-turn penalties)

Both tables are approximations: they ignore which road you arrived on at a
stop. After choosing an order, the router re-routes it exactly.
"""

import networkx as nx
# OR-Tools moved its routing code in newer versions. Try the new location
# first, then fall back to the old one so either version works.
try:
    from ortools.routing import enums_pb2 as routing_enums_pb2
    from ortools.routing import pywraprouting as pywrapcp
except ImportError:
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app.routing.van_router import segments_arriving_at

# Stand-in for "cannot get there", so the solver avoids that pair of points.
UNREACHABLE_COST = 10_000_000

SOLVER_TIME_LIMIT_SECONDS = 1


def build_distance_matrix(road_graph, points):
    """Table of plain driving distances (metres) between every pair of points."""
    matrix = []

    for from_node in points:
        distances_from_here = nx.single_source_dijkstra_path_length(
            road_graph, from_node, weight="length"
        )

        row = []
        for to_node in points:
            if to_node in distances_from_here:
                row.append(int(round(distances_from_here[to_node])))
            else:
                row.append(UNREACHABLE_COST)
        matrix.append(row)

    return matrix


def cheapest_van_cost_from_point(road_graph, turn_graph, from_node):
    """Cheapest van cost from one intersection to every road segment on the map.

    We don't know which road we arrived at from_node on, so leaving costs only
    the length of the first segment (no U-turn penalty at the very start).
    """
    working_graph = turn_graph.copy()  # copy so the original is not changed

    for _, next_node, key, segment in road_graph.out_edges(from_node, keys=True, data=True):
        first_segment_id = (from_node, next_node, key)
        working_graph.add_edge("SOURCE", first_segment_id, cost=segment["length"])

    if "SOURCE" not in working_graph:
        return {}  # this intersection has no roads leading out of it

    return nx.single_source_dijkstra_path_length(working_graph, "SOURCE", weight="cost")


def cheapest_arrival_cost(road_graph, costs_from_here, to_node):
    """Cheapest cost of arriving at to_node by any road leading into it."""
    cheapest = None

    for arrival_segment in segments_arriving_at(road_graph, to_node):
        if arrival_segment not in costs_from_here:
            continue

        cost = costs_from_here[arrival_segment]
        if cheapest is None or cost < cheapest:
            cheapest = cost

    if cheapest is None:
        return UNREACHABLE_COST
    return int(round(cheapest))


def build_van_cost_matrix(road_graph, turn_graph, points):
    """Table of van-aware costs between every pair of points."""
    matrix = []

    for from_index, from_node in enumerate(points):
        costs_from_here = cheapest_van_cost_from_point(road_graph, turn_graph, from_node)

        row = []
        for to_index, to_node in enumerate(points):
            if from_index == to_index:
                row.append(0)
            else:
                row.append(cheapest_arrival_cost(road_graph, costs_from_here, to_node))
        matrix.append(row)

    return matrix


def choose_stop_order(cost_matrix, time_limit_seconds=SOLVER_TIME_LIMIT_SECONDS):
    """Pick the order to visit the stops, given a table of costs.

    Point 0 is the start and the last point is the end. Both are fixed.
    Returns the stops' positions in the table (1 to n-2) in the order to visit them.
    """
    point_count = len(cost_matrix)
    start_index = 0
    end_index = point_count - 1

    index_manager = pywrapcp.RoutingIndexManager(point_count, 1, [start_index], [end_index])
    routing_model = pywrapcp.RoutingModel(index_manager)

    def cost_between(from_routing_index, to_routing_index):
        from_point = index_manager.IndexToNode(from_routing_index)
        to_point = index_manager.IndexToNode(to_routing_index)
        return cost_matrix[from_point][to_point]

    cost_callback_index = routing_model.RegisterTransitCallback(cost_between)
    routing_model.SetArcCostEvaluatorOfAllVehicles(cost_callback_index)

    search_settings = pywrapcp.DefaultRoutingSearchParameters()
    search_settings.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_settings.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_settings.time_limit.seconds = time_limit_seconds

    solution = routing_model.SolveWithParameters(search_settings)
    if solution is None:
        raise RuntimeError("OR-Tools could not find an order.")

    # Walk through the solution from start to end, collecting each point visited.
    visit_order = []
    routing_index = routing_model.Start(0)
    while not routing_model.IsEnd(routing_index):
        visit_order.append(index_manager.IndexToNode(routing_index))
        routing_index = solution.Value(routing_model.NextVar(routing_index))
    visit_order.append(index_manager.IndexToNode(routing_index))  # the end point

    stops_only = visit_order[1:-1]  # drop the start and end
    return stops_only