import os

import osmnx as ox

# Pick a neighbourhood. A few square kilometres is plenty.
place = "Kitsilano, Vancouver, British Columbia, Canada"

# Download its roads. "drive" means only roads a vehicle can use.
G = ox.graph_from_place(place, network_type="drive")

# Count what we got.
print("Intersections:", len(G.nodes))
print("Road segments:", len(G.edges))

# Save the map to a file so we don't have to download it again.
os.makedirs("data", exist_ok=True)
ox.save_graphml(G, "data/neighbourhood.graphml")

# Turn the map into tables so we can look at the details.
nodes, edges = ox.graph_to_gdfs(G)
print("\nInformation stored about each road segment:")
print(list(edges.columns))

# Count the road types. "highway" is OpenStreetMap's word for road type.
print("\nRoad types:")
print(edges["highway"].astype(str).value_counts())

# Draw the map. A window opens. Close it to finish.
ox.plot_graph(G)