from fastapi import APIRouter
from app.ml.predictor import predict_traffic_rate

router = APIRouter(prefix="/prediction", tags=["ML Prediction"])

@router.get("/traffic")
def predict(hour: int = None):

    rate = predict_traffic_rate(hour)

    return {
        "hour": hour,
        "predicted_traffic_rate": rate
    }