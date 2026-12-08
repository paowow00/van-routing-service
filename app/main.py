from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Van Routing Service")


class Stop(BaseModel):
    """One delivery stop, given as a map coordinate."""

    latitude: float
    longitude: float


class RouteRequest(BaseModel):
    """What a client sends when it asks for a route."""

    depot: Stop
    stops: list[Stop]


@app.get("/health")
def check_health():
    return {"status": "ok"}


# POST means "here is some data". FastAPI reads the request, checks that it
# matches RouteRequest, and hands it to this function.
@app.post("/routes")
def create_route(request: RouteRequest):
    number_of_stops = len(request.stops)

    return {
        "message": "Request received. Routing is not connected yet.",
        "number_of_stops": number_of_stops,
        "depot": request.depot,
    }