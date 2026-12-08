"""
try_planner.py

Calls the planner directly with a few hand-picked coordinates, to check it
works before connecting it to the web service.
"""

from app.routing.planner import load_road_map, plan_van_route

GRAPH_FILE = "data/neighbourhood.graphml"

# Coordinates are (longitude, latitude). These are rough points in Kitsilano.
depot = (-123.1550, 49.2680)
stops = [
    (-123.1550, 49.2685),
    (-123.1700, 49.2640),
    (-123.1612, 49.2702),
    (-123.1580, 49.2655),
]

road_graph = load_road_map(GRAPH_FILE)
plan = plan_van_route(road_graph, depot, stops)

print("Visiting order (positions in the list above):", plan["visiting_order"])
print(f"Total distance: {plan['distance_m']:.0f} m")
print("U-turns:", plan["u_turns"])