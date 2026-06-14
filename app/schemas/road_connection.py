from pydantic import BaseModel

class RoadConnectionCreate(BaseModel):
    from_intersection_id: int
    to_intersection_id: int
    travel_time: float
    distance: float
    queue_length: float = 0
    average_delay: float = 0

class RoadConnectionOut(RoadConnectionCreate):
    id: int

    class Config:
        from_attributes = True


class RouteOptimizationRequest(BaseModel):
    start_intersection_id: int
    destination_intersection_id: int