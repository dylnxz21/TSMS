from pydantic import BaseModel
from datetime import datetime
from typing import Any

class SimulationResultRead(BaseModel):
    id: int
    intersection_id: int
    plan_id: int
    scenario_id: int
    created_at: datetime
    result_data: dict[str, Any]

    class Config:
        from_attributes = True