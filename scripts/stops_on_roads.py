"""
stops_on_roads.py

Places delivery stops at building locations (map coordinates) instead of at
intersections.

How it works:
  1. A stop is a coordinate (longitude, latitude), for example a building.
  2. Find the road segment closest to that coordinate.
  3. Split that segment in two at the closest point, creating a new "stop node"
     partway along the block. The stop node becomes part of the road graph, so
     the router can drive to it like to any intersection.
"""

import osmnx as ox
from shapely.geometry import LineString, Point

# Keep stops away from the very corners of a block, so a stop is never
# sitting exactly on an intersection.
MIN_FRACTION_ALONG_BLOCK = 0.05
MAX_FRACTION_ALONG_BLOCK = 0.95


def load_building_points(place_name):
    """Download building outlines and return one (longitude, latitude) per building."""
    buildings = ox.features_from_place(place_name, tags={"building": True})

    # representative_point() gives a point guaranteed to lie inside each building.
    inside_points = buildings.geometry.representative_point()

    building_points = []
    for point in inside_points:
        building_points.append((point.x, point.y))

    return building_points


def keep_points_inside_graph(points, road_graph):
    """Drop any points that lie outside the area covered by the road graph."""
    x_values = []
    y_values = []
    for _, node_data in road_graph.nodes(data=True):
        x_values.append(node_data["x"])
        y_values.append(node_data["y"])

    west, east = min(x_values), max(x_values)
    south, north = min(y_values), max(y_values)

    points_inside = []
    for longitude, latitude in points:
        is_inside = west <= longitude <= east and south <= latitude <= north
        if is_inside:
            points_inside.append((longitude, latitude))

    return points_inside


def snap_to_nearest_road(road_graph, longitude, latitude):
    """Find the road segment closest to a coordinate. Returns (from_node, to_node, key)."""
    from_node, to_node, key = ox.distance.nearest_edges(
        road_graph, X=longitude, Y=latitude
    )
    return from_node, to_node, key


def get_road_line(road_graph, from_node, to_node, key):
    """The shape of a road segment as a line.

    Curved roads store their shape. For straight ones we draw a straight line
    between the two intersections.
    """
    road_data = road_graph.edges[from_node, to_node, key]

    if "geometry" in road_data:
        return road_data["geometry"]

    from_point = (road_graph.nodes[from_node]["x"], road_graph.nodes[from_node]["y"])
    to_point = (road_graph.nodes[to_node]["x"], road_graph.nodes[to_node]["y"])
    return LineString([from_point, to_point])


def find_reverse_road(road_graph, from_node, to_node, key):
    """Find the segment running the opposite way along the same road, if there is one.

    Two-way streets are stored as two separate segments, one per direction.
    Returns the reverse segment's key, or None for a one-way street.
    """
    osmid = road_graph.edges[from_node, to_node, key].get("osmid")
    reverse_roads = road_graph.get_edge_data(to_node, from_node)

    if reverse_roads is None:
        return None

    for reverse_key, reverse_data in reverse_roads.items():
        if reverse_data.get("osmid") == osmid:
            return reverse_key

    return None


def split_road(road_graph, from_node, to_node, key, new_node, fraction):
    """Replace one road segment with two pieces that meet at new_node.

    fraction is how far along the segment (0 to 1, measured from from_node)
    the new node sits. Each piece gets its share of the original length.
    """
    original_data = dict(road_graph.edges[from_node, to_node, key])
    total_length = original_data["length"]

    # Both pieces keep the road's labels (type, name, one-way, and so on).
    # We drop the curve shape and the length, because both change when we split.
    shared_data = {}
    for name, value in original_data.items():
        if name not in ("geometry", "length"):
            shared_data[name] = value

    first_piece_length = total_length * fraction
    second_piece_length = total_length * (1 - fraction)

    road_graph.add_edge(from_node, new_node, length=first_piece_length, **shared_data)
    road_graph.add_edge(new_node, to_node, length=second_piece_length, **shared_data)
    road_graph.remove_edge(from_node, to_node, key)


def add_stop_to_graph(road_graph, stop_node, longitude, latitude):
    """Place one stop on the nearest road by splitting that road at the stop."""
    from_node, to_node, key = snap_to_nearest_road(road_graph, longitude, latitude)

    # How far along the block is the closest point to the building?
    road_line = get_road_line(road_graph, from_node, to_node, key)
    building_point = Point(longitude, latitude)
    fraction = road_line.project(building_point, normalized=True)
    fraction = max(MIN_FRACTION_ALONG_BLOCK, min(fraction, MAX_FRACTION_ALONG_BLOCK))

    # Create the stop node at that spot on the road.
    stop_location = road_line.interpolate(fraction, normalized=True)
    road_graph.add_node(stop_node, x=stop_location.x, y=stop_location.y)

    # Look up the opposite-direction segment BEFORE we remove anything.
    reverse_key = find_reverse_road(road_graph, from_node, to_node, key)

    split_road(road_graph, from_node, to_node, key, stop_node, fraction)

    # On a two-way street, split the other direction too. Measured from the
    # other end, the stop is (1 - fraction) of the way along.
    if reverse_key is not None:
        split_road(road_graph, to_node, from_node, reverse_key, stop_node, 1 - fraction)


def add_stops_to_graph(road_graph, building_points):
    """Return a copy of the graph with every building added as a stop node.

    Also returns the stop nodes' names, in the same order as building_points.
    """
    graph_with_stops = road_graph.copy()  # copy so the original is not changed
    stop_nodes = []

    for index, (longitude, latitude) in enumerate(building_points):
        stop_node = f"stop_{index}"
        add_stop_to_graph(graph_with_stops, stop_node, longitude, latitude)
        stop_nodes.append(stop_node)

    return graph_with_stops, stop_nodes