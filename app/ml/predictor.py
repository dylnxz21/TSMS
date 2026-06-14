import joblib
from datetime import datetime

model = joblib.load("traffic_model.pkl")

def predict_traffic_rate(hour=None):
    if hour is None:
        hour = datetime.now().hour

    pred = model.predict([[hour]])[0]

    return max(pred, 0.01)