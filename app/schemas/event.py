from pydantic import BaseModel, Field
from typing import Optional, Any

class EventCreate(BaseModel):
    scenario_id: int
    type: str = Field(..., min_length=1, max_length=50)
    start_time: int = Field(..., ge=0)
    end_time: int = Field(..., ge=1)
    direction: str = Field(..., description="NS or EW")
    intensity: int = Field(2, ge=1, le=20)
    meta: dict[str, Any] = Field(default_factory=dict)

class EventRead(BaseModel):
    id: int
    scenario_id: int
    type: str
    start_time: int
    end_time: int
    direction: str
    intensity: int
    meta: dict[str, Any]

    class Config:
        from_attributes = True