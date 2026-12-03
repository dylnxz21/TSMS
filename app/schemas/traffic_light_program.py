from pydantic import BaseModel, Field
from typing import Any


class TrafficLightProgramCreate(BaseModel):

    intersection_id: int

    name: str = Field(
        ...,
        min_length=1,
        max_length=100
    )

    # All-red safety clearance time in seconds.
    all_red: int = Field(
        default=2,
        ge=0
    )

    phases: list[
        dict[str, Any]
    ] = Field(
        ...,
        min_length=1
    )


class TrafficLightProgramRead(BaseModel):

    id: int

    intersection_id: int

    name: str

    all_red: int

    phases: list[
        dict[str, Any]
    ]

    class Config:
        from_attributes = True