import pandas as pd
from sklearn.linear_model import LinearRegression
import joblib

# Example training data
data = {
    "hour": [6,7,8,9,10,11,12,13,14,15,16,17,18],
    "traffic_rate": [0.2,0.35,0.6,0.5,0.4,0.3,0.25,0.28,0.35,0.45,0.7,0.8,0.65]
}

df = pd.DataFrame(data)

X = df[["hour"]]
y = df["traffic_rate"]

model = LinearRegression()
model.fit(X, y)

joblib.dump(model, "traffic_model.pkl")

print("Model trained and saved.")