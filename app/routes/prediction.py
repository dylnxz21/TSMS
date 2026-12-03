from datetime import datetime

from fastapi import APIRouter, Query

from app.ml.predictor import predict_traffic_rate


router = APIRouter(
    prefix="/prediction",
    tags=["ML Prediction"]
)


@router.get("/traffic")
def predict(
    hour: int | None = Query(default=None, ge=0, le=23)
):
    effective_hour = (
        datetime.now().hour if hour is None else hour
    )

    rate = float(predict_traffic_rate(effective_hour))

    return {
        "hour": effective_hour,
        "hour_source": (
            "server_local_clock" if hour is None else "request"
        ),
        "predicted_traffic_rate": rate,
        "model_scope": "demonstration",
        "training_hour_range": [6, 18],
        "outside_training_hours": not 6 <= effective_hour <= 18,
        "rate_unit": "unspecified",
        "validated_for_sumo": False
    }