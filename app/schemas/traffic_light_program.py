from pydantic import BaseModel, Field
from typing import Any

class TrafficLightProgramCreate(BaseModel):
    intersection_id: int
    name: str = Field(..., min_length=1, max_length=100)

    # List of dicts like {"phase": "NS_GREEN", "duration": 30}
    phases: list[dict[str, Any]] = Field(..., min_length=1)

class TrafficLightProgramRead(BaseModel):
    id: int
    intersection_id: int
    name: str
    phases: list[dict[str, Any]]

    class Config:
        from_attributes = True