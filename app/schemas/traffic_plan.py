from pydantic import BaseModel, Field
from typing import Optional, Any


class TrafficPlanCreate(BaseModel):

    name: str = Field(
        ...,
        min_length=1,
        max_length=100
    )

    description: Optional[str] = None

    # Every NEW plan must belong to an intersection
    intersection_id: int = Field(
        ...,
        gt=0
    )

    mode: str = Field(
        ...,
        description="fixed or adaptive"
    )

    # Required only when mode = fixed
    program_id: Optional[int] = None

    options: dict[str, Any] = Field(
        default_factory=dict
    )


class TrafficPlanRead(BaseModel):

    id: int

    name: str

    description: Optional[str]

    # Temporarily optional because some older
    # adaptive plans were created before
    # intersection_id existed.
    intersection_id: Optional[int] = None

    mode: str

    program_id: Optional[int]

    options: dict[str, Any]

    class Config:
        from_attributes = True