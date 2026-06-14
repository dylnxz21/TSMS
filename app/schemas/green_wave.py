from pydantic import BaseModel
from typing import List


class GreenWaveRequest(BaseModel):
    emergency_vehicle_type: str
    route: List[int]
    priority_duration: int = 60


class GreenWaveResponse(BaseModel):
    emergency_vehicle_type: str
    green_wave_route: List[int]
    priority_duration: int
    affected_intersections: int
    status: str
    message: str