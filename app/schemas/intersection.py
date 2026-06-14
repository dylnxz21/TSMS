from pydantic import BaseModel, Field
from typing import Optional

class IntersectionCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    location: Optional[str] = Field(None, max_length=200)
    number_of_lanes: int = Field(..., ge=1, le=50)
    description: Optional[str] = None

class IntersectionRead(BaseModel):
    id: int
    name: str
    location: Optional[str]
    number_of_lanes: int
    description: Optional[str]

    class Config:
        from_attributes = True  # for SQLAlchemy -> Pydantic