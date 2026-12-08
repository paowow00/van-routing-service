from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from app.routing.planner import load_road_map, plan_van_route
from app.routing.stops_on_roads import keep_points_inside_graph

# The road map file. The server must be started from the project folder
# for this relative path to be found.
GRAPH_FILE = "data/neighbourhood.graphml"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs once when the server starts (everything before 'yield')
    and once when it shuts down (everything after it)."""
    app.state.road_graph = load_road_map(GRAPH_FILE)
    yield
    # Nothing to clean up when the server shuts down.


app = FastAPI(title="Van Routing Service", lifespan=lifespan)


class Stop(BaseModel):
    """One location on the map. Latitude and longitude must be real values."""

    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class RouteRequest(BaseModel):
    """What a client sends when it asks for a route."""

    depot: Stop
    stops: list[Stop] = Field(min_length=1, max_length=100)


class RouteResponse(BaseModel):
    """What the service sends back."""

    visiting_order: list[int]  # positions in the request's stops list, in visiting order
    distance_m: float
    u_turns: int


@app.get("/health")
def check_health():
    return {"status": "ok"}


@app.post("/routes", response_model=RouteResponse)
def create_route(route_request: RouteRequest, http_request: Request):
    # The map that was loaded when the server started.
    road_graph = http_request.app.state.road_graph

    # The planner wants (longitude, latitude) pairs.
    depot = (route_request.depot.longitude, route_request.depot.latitude)
    stops = []
    for stop in route_request.stops:
        stops.append((stop.longitude, stop.latitude))

    # Reject any location outside the area the loaded map covers.
    all_points = [depot] + stops
    points_inside_map = keep_points_inside_graph(all_points, road_graph)
    if len(points_inside_map) != len(all_points):
        raise HTTPException(
            status_code=422,
            detail="One or more locations are outside the area covered by the road map.",
        )

    return plan_van_route(road_graph, depot, stops)