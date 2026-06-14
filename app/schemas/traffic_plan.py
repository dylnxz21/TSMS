from pydantic import BaseModel, Field
from typing import Optional, Any

class TrafficPlanCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None

    mode: str = Field(..., description="fixed or adaptive")

    # Required if mode=fixed
    program_id: Optional[int] = None

    options: dict[str, Any] = Field(default_factory=dict)

class TrafficPlanRead(BaseModel):
    id: int
    name: str
    description: Optional[str]
    mode: str
    program_id: Optional[int]
    options: dict[str, Any]

    class Config:
        from_attributes = True