"""
train_delay.py — Shipment delay classifier (ON_TIME / MINOR_DELAY / MAJOR_DELAY).

Uses SYNTHETIC data (04_AI_DATA/delay_prediction/delay_*.csv). For a real deployment, replace
with historical shipment data, or supplement using the real Kaggle logistics datasets referenced
in 01_REAL_PUBLIC_DATA/logistics_supply_chain/README.txt and smart_logistics/README.txt.

Install: pip install scikit-learn pandas xgboost
Usage: python train_delay.py
"""
import pandas as pd
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import classification_report
import joblib

try:
    from xgboost import XGBClassifier
    MODEL_CLS = lambda: XGBClassifier(n_estimators=200, max_depth=5, random_state=42, eval_metric="mlogloss")
except ImportError:
    from sklearn.ensemble import RandomForestClassifier
    MODEL_CLS = lambda: RandomForestClassifier(n_estimators=200, random_state=42)

BASE = Path(__file__).resolve().parents[1] / "04_AI_DATA" / "delay_prediction"

def main():
    train = pd.read_csv(BASE / "delay_train.csv")
    test = pd.read_csv(BASE / "delay_test.csv")

    features = ["route_matched", "consolidated"]
    target = "delay_class"

    train = train.dropna(subset=[target])
    test = test.dropna(subset=[target])

    for df in (train, test):
        df["route_matched"] = df["route_matched"].astype(int)
        df["consolidated"] = df["consolidated"].astype(int)

    le = LabelEncoder()
    y_train = le.fit_transform(train[target])
    y_test = le.transform(test[target])

    model = MODEL_CLS()
    model.fit(train[features], y_train)

    preds = model.predict(test[features])
    print(classification_report(y_test, preds, target_names=le.classes_))

    joblib.dump({"model": model, "label_encoder": le}, "delay_model.joblib")
    print("Saved model to delay_model.joblib")
    print("\nNOTE: features here are deliberately minimal (synthetic data has limited real signal).")
    print("Add real features (weather, port congestion, traffic) once real datasets are integrated.")

if __name__ == "__main__":
    main()
