from pathlib import Path
import joblib
import pandas as pd

RF_MODEL_FILE = Path("app/ml/random_forest_delay.pkl")
GB_MODEL_FILE = Path("app/ml/gradient_boosting_delay.pkl")


def load_models():
    if not RF_MODEL_FILE.exists() or not GB_MODEL_FILE.exists():
        raise FileNotFoundError("Trained model files not found. Run train_models first.")
    rf = joblib.load(RF_MODEL_FILE)
    gb = joblib.load(GB_MODEL_FILE)
    return rf, gb


def predict_delay(payload: dict):
    rf, gb = load_models()

    df = pd.DataFrame([payload])

    rf_pred = float(rf.predict(df)[0])
    gb_pred = float(gb.predict(df)[0])

    return {
        "random_forest_predicted_delay": round(rf_pred, 3),
        "gradient_boosting_predicted_delay": round(gb_pred, 3),
    }