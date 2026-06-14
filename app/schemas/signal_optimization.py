from pydantic import BaseModel

class SignalOptimizationRequest(BaseModel):
    north: int
    south: int
    east: int
    west: int
    cycle_time: int = 90
    all_red: int = 5


class SignalOptimizationResponse(BaseModel):
    ns_green: int
    ew_green: int
    all_red: int
    cycle_time: int
    ns_demand: int
    ew_demand: int
    reason: str