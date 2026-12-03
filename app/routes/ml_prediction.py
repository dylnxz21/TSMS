from fastapi import APIRouter, Depends
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.ml.predictor_real import predict_delay
from app.services.auth_dependencies import require_analyst


router = APIRouter(
    prefix="/ml",
    tags=["ML Prediction"]
)


class DelayPredictionRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    run_type: Literal["fixed", "adaptive"]
    duration: Literal[600]

    # Vehicles per second.
    north: float = Field(ge=0.05, le=0.35)
    south: float = Field(ge=0.05, le=0.35)
    east: float = Field(ge=0.05, le=0.25)
    west: float = Field(ge=0.05, le=0.25)

    # Timing values in seconds; unused parameters remain zero.
    ns_green: float = 0
    ew_green: float = 0
    all_red: float = Field(ge=2, le=4)

    min_green: float = 0
    max_green: float = 0
    review_interval: float = 0
    service_time: float = 0

    @model_validator(mode="after")
    def validate_controller_parameters(self):
        if self.run_type == "fixed":
            limits = {
                "ns_green": (15, 50),
                "ew_green": (10, 40)
            }
            unused = (
                "min_green",
                "max_green",
                "review_interval",
                "service_time"
            )
        else:
            limits = {
                "min_green": (8, 15),
                "max_green": (30, 70),
                "review_interval": (5, 15),
                "service_time": (1.5, 2.5)
            }
            unused = ("ns_green", "ew_green")

        for name, (minimum, maximum) in limits.items():
            value = getattr(self, name)

            if not minimum <= value <= maximum:
                raise ValueError(
                    f"{name} must be between "
                    f"{minimum} and {maximum}"
                )

        for name in unused:
            if getattr(self, name) != 0:
                raise ValueError(
                    f"{name} must be zero for {self.run_type} mode"
                )

        return self
@router.post(
    "/predict-delay",
    dependencies=[Depends(require_analyst)]
)
def predict_delay_endpoint(
    payload: DelayPredictionRequest
):
    # Convert request to dictionary
    data = payload.model_dump()

    # Automatically compute engineered features
    data["ns_total"] = (
        data["north"]
        + data["south"]
    )

    data["ew_total"] = (
        data["east"]
        + data["west"]
    )

    data["total_inflow"] = (
        data["north"]
        + data["south"]
        + data["east"]
        + data["west"]
    )

    # Perform ML prediction
    result = predict_delay(data)

    return {
        "input": data,
        "prediction": result
    }