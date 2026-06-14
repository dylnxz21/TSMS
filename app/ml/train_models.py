from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder


DATA_FILE = Path("app/ml/simulation_dataset.csv")
RF_MODEL_FILE = Path("app/ml/random_forest_delay.pkl")
GB_MODEL_FILE = Path("app/ml/gradient_boosting_delay.pkl")


def train():
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Dataset not found: {DATA_FILE}")

    df = pd.read_csv(DATA_FILE)

    target = "avg_delay_seconds"

    feature_cols = [
        "run_type", "duration",
        "north", "south", "east", "west",
        "ns_total", "ew_total", "total_inflow",
        "ns_green", "ew_green", "all_red",
        "min_green", "max_green", "review_interval", "service_time",
    ]

    X = df[feature_cols]
    y = df[target]

    categorical_features = ["run_type"]
    numeric_features = [c for c in feature_cols if c not in categorical_features]

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", Pipeline([
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("onehot", OneHotEncoder(handle_unknown="ignore")),
            ]), categorical_features),
            ("num", Pipeline([
                ("imputer", SimpleImputer(strategy="median")),
            ]), numeric_features),
        ]
    )

    rf_pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("model", RandomForestRegressor(
            n_estimators=200,
            max_depth=12,
            random_state=42,
            n_jobs=-1,
        )),
    ])

    gb_pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("model", GradientBoostingRegressor(
            n_estimators=200,
            learning_rate=0.05,
            max_depth=3,
            random_state=42,
        )),
    ])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    rf_pipeline.fit(X_train, y_train)
    gb_pipeline.fit(X_train, y_train)

    rf_pred = rf_pipeline.predict(X_test)
    gb_pred = gb_pipeline.predict(X_test)

    rf_mae = mean_absolute_error(y_test, rf_pred)
    rf_rmse = root_mean_squared_error(y_test, rf_pred)

    gb_mae = mean_absolute_error(y_test, gb_pred)
    gb_rmse = root_mean_squared_error(y_test, gb_pred)

    joblib.dump(rf_pipeline, RF_MODEL_FILE)
    joblib.dump(gb_pipeline, GB_MODEL_FILE)

    print("Models trained and saved.")
    print(f"Random Forest  -> MAE: {rf_mae:.4f}, RMSE: {rf_rmse:.4f}")
    print(f"Gradient Boost -> MAE: {gb_mae:.4f}, RMSE: {gb_rmse:.4f}")


if __name__ == "__main__":
    train()