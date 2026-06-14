from fastapi import APIRouter
from pydantic import BaseModel

from app.ml.predictor_real import predict_delay

router = APIRouter(prefix="/ml", tags=["ML Prediction"])


class DelayPredictionRequest(BaseModel):
    run_type: str
    duration: int

    north: float
    south: float
    east: float
    west: float

    ns_total: float
    ew_total: float
    total_inflow: float

    ns_green: float = 0
    ew_green: float = 0
    all_red: float = 0

    min_green: float = 0
    max_green: float = 0
    review_interval: float = 0
    service_time: float = 0


@router.post("/predict-delay")
def predict_delay_endpoint(payload: DelayPredictionRequest):
    result = predict_delay(payload.model_dump())
    return {
        "input": payload.model_dump(),
        "prediction": result,
    }