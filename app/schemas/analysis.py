from pydantic import BaseModel, Field
from typing import Optional

class ComparePlansRequest(BaseModel):
    intersection_id: int
    scenario_id: int
    plan_ids: list[int] = Field(..., min_length=2)

    # weights for scoring (you can tune later)
    w_delay: float = 1.0
    w_queue: float = 0.5
    w_throughput: float = 0.2

    save_results: bool = True


class PlanComparisonRow(BaseModel):
    plan_id: int
    plan_name: str
    saved_result_id: Optional[int] = None

    throughput: int
    avg_delay_seconds: float
    avg_queue_length: float

    score: float
    rank: int