from pydantic import BaseModel
from typing import Optional

class IncidentCreate(BaseModel):
    connection_id: int
    incident_type: str
    severity: int
    description: Optional[str] = None
    active: bool = True

class IncidentOut(IncidentCreate):
    id: int
    delay_impact: float
    queue_impact: float

    class Config:
        from_attributes = True