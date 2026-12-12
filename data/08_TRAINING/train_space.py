"""
train_space.py — Space estimation mismatch/regression model.

Uses SYNTHETIC data (04_AI_DATA/space_estimation/space_*.csv). Good for building/testing the
pipeline end-to-end; re-run against real inspection logs once your app has collected them.

Install: pip install scikit-learn pandas
Usage: python train_space.py
"""
import pandas as pd
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_absolute_percentage_error
import joblib

BASE = Path(__file__).resolve().parents[1] / "04_AI_DATA" / "space_estimation"

def main():
    train = pd.read_csv(BASE / "space_train.csv")
    test = pd.read_csv(BASE / "space_test.csv")

    features = ["space_provider_declared_m3", "confidence_score", "mismatch_m3"]
    target = "target_available_space_m3"

    X_train, y_train = train[features], train[target]
    X_test, y_test = test[features], test[target]

    model = RandomForestRegressor(n_estimators=200, random_state=42)
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    mae = mean_absolute_error(y_test, preds)
    mape = mean_absolute_percentage_error(y_test, preds)
    print(f"MAE: {mae:.3f} m3 | MAPE: {mape*100:.2f}%")

    joblib.dump(model, "space_estimation_model.joblib")
    print("Saved model to space_estimation_model.joblib")

if __name__ == "__main__":
    main()
