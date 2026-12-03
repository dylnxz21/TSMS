from typing import Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class ComparePlansRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    scenario_id: int = Field(gt=0)

    plan_ids: list[int] = Field(min_length=2)

    w_delay: float = Field(default=1.0, ge=0)
    w_queue: float = Field(default=0.5, ge=0)
    w_throughput: float = Field(default=0.2, ge=0)

    save_results: bool = True

    @model_validator(mode="after")
    def validate_comparison(self):
        if any(plan_id <= 0 for plan_id in self.plan_ids):
            raise ValueError("Plan IDs must be positive")

        if len(set(self.plan_ids)) < 2:
            raise ValueError(
                "At least two different Traffic Plans are required"
            )

        if not any(
            weight > 0
            for weight in (
                self.w_delay,
                self.w_queue,
                self.w_throughput,
            )
        ):
            raise ValueError(
                "At least one comparison weight must be greater than zero"
            )

        return self
class PlanComparisonRow(BaseModel):

    plan_id: int

    plan_name: str

    plan_mode: str

    intersection_id: int

    saved_result_id: Optional[int] = None

    throughput: int

    avg_delay_seconds: float

    avg_queue_length: float

    score: float

    rank: int