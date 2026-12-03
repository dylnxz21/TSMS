from pydantic import BaseModel, Field
from typing import List, Any


# ======================================================
# GREEN WAVE REQUEST
# ======================================================

class GreenWaveRequest(BaseModel):

    emergency_vehicle_type: str = Field(
        ...,
        min_length=1
    )

    # --------------------------------------------------
    # START INTERSECTION
    # --------------------------------------------------
    #
    # The analyst does not enter the complete route.
    # Dijkstra calculates the route automatically.
    # --------------------------------------------------

    start_intersection_id: int = Field(
        ...,
        gt=0
    )


    # --------------------------------------------------
    # DESTINATION INTERSECTION
    # --------------------------------------------------

    destination_intersection_id: int = Field(
        ...,
        gt=0
    )


    # --------------------------------------------------
    # TRAFFIC PLAN IDS
    # --------------------------------------------------
    #
    # One fixed Traffic Plan must be supplied for every
    # intersection in the route calculated by Dijkstra.
    #
    # Example:
    #
    # Dijkstra finds:
    #
    # 1 -> 3 -> 6 -> 5
    #
    # Then:
    #
    # traffic_plan_ids = [1, 9, 12, 14]
    #
    # Plan 1  -> Intersection 1
    # Plan 9  -> Intersection 3
    # Plan 12 -> Intersection 6
    # Plan 14 -> Intersection 5
    # --------------------------------------------------

    traffic_plan_ids: List[int] = Field(
        ...,
        min_length=2
    )


    # --------------------------------------------------
    # ROUTE DIRECTIONS
    # --------------------------------------------------
    #
    # One direction must be supplied for every road
    # segment in the route calculated by Dijkstra.
    #
    # Example:
    #
    # Dijkstra finds:
    #
    # 1 -> 3 -> 6 -> 5
    #
    # This route contains 3 road segments:
    #
    # 1 -> 3
    # 3 -> 6
    # 6 -> 5
    #
    # Therefore:
    #
    # route_directions = ["NS", "EW", "NS"]
    #
    # Each value tells the Green Wave simulation which
    # signal direction the emergency vehicle is using
    # when approaching the next intersection.
    #
    # Allowed values:
    #
    # "NS" = North-South
    # "EW" = East-West
    # --------------------------------------------------

    route_directions: List[str] = Field(
        ...,
        min_length=1
    )


    # --------------------------------------------------
    # PRIORITY DURATION
    # --------------------------------------------------
    #
    # Maximum amount of normal signal waiting that
    # emergency priority can remove at each upcoming
    # intersection.
    # --------------------------------------------------

    priority_duration: int = Field(
        default=60,
        gt=0
    )


# ======================================================
# GREEN WAVE RESPONSE
# ======================================================

class GreenWaveResponse(BaseModel):

    emergency_vehicle_type: str


    # --------------------------------------------------
    # ROUTE SELECTED BY DIJKSTRA
    # --------------------------------------------------

    green_wave_route: List[int]


    # --------------------------------------------------
    # TRAFFIC PLANS USED ALONG THE ROUTE
    # --------------------------------------------------

    traffic_plan_ids: List[int]


    # --------------------------------------------------
    # PRIORITY INFORMATION
    # --------------------------------------------------

    priority_duration: int

    affected_intersections: int


    # --------------------------------------------------
    # TRAVEL INFORMATION
    # --------------------------------------------------

    

    

    


    # --------------------------------------------------
    # JOURNEY COMPARISON
    # --------------------------------------------------

    estimated_travel_time_before: float

    estimated_travel_time_after: float

    estimated_time_saved_seconds: float


    # --------------------------------------------------
    # DETAILED ROUTE SIMULATION
    # --------------------------------------------------

    route_simulation_log: List[
        dict[str, Any]
    ]


    # --------------------------------------------------
    # RESULT STATUS
    # --------------------------------------------------

    status: str

    message: str