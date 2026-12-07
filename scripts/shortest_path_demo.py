import networkx as nx
import osmnx as ox

# Load the map you saved earlier (no download needed).
G = ox.load_graphml("data/neighbourhood.graphml")

# Two locations as (latitude, longitude). These are rough points in Kitsilano.
# To use your own: in Google Maps, right-click a spot and the coordinates appear at the top.
start = (49.2685, -123.1550)
end = (49.2640, -123.1700)

# A route runs from intersection to intersection, so find the nearest intersection to each point.
# Note: this function wants longitude first, then latitude.
start_node = ox.distance.nearest_nodes(G, X=start[1], Y=start[0])
end_node = ox.distance.nearest_nodes(G, X=end[1], Y=end[0])

# Find the shortest path by road length (in metres). The result is a list of intersection IDs.
route = nx.shortest_path(G, start_node, end_node, weight="length")

# Add up the lengths of all the segments on the route.
total_m = nx.path_weight(G, route, weight="length")
print(f"Route: {len(route)} intersections, {total_m:.0f} metres")

# Print the streets used, in order, with their road type.
print("\nStreets along the route:")
last_name = None
for u, v in zip(route[:-1], route[1:]):
    edges_between = G.get_edge_data(u, v)
    best = min(edges_between.values(), key=lambda e: e["length"])
    name = best.get("name", "(unnamed)")
    if isinstance(name, list):
        name = " / ".join(name)
    if name != last_name:
        print(" -", name, f"({best.get('highway')})")
        last_name = name

# Draw the route. Close the window to finish.
ox.plot_graph_route(G, route)