from pydantic import BaseModel, Field
from typing import Optional, Any


class ScenarioCreate(BaseModel):

    name: str = Field(
        ...,
        min_length=1,
        max_length=120
    )

    description: Optional[str] = None

    start_time: int = Field(
        default=0,
        ge=0,
        description="simulation start time in seconds"
    )

    duration: int = Field(
        ...,
        ge=10,
        description="simulation duration in seconds"
    )

    baseline_inflow: dict[str, Any] = Field(
        default_factory=dict
    )


class ScenarioRead(BaseModel):

    id: int

    name: str

    description: Optional[str]

    start_time: int

    duration: int

    baseline_inflow: dict[str, Any]

    class Config:
        from_attributes = True