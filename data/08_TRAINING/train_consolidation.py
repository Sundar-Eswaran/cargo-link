"""
train_consolidation.py — Predict consolidation group outcome status
(FORMED / LOADED / SHIPPED / DELIVERED) from combined cargo attributes.

Uses SYNTHETIC data (04_AI_DATA/consolidation/consolidation_*.csv).

Install: pip install scikit-learn pandas
Usage: python train_consolidation.py
"""
import pandas as pd
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
from sklearn.preprocessing import LabelEncoder
import joblib

BASE = Path(__file__).resolve().parents[1] / "04_AI_DATA" / "consolidation"

def main():
    train = pd.read_csv(BASE / "consolidation_train.csv")
    test = pd.read_csv(BASE / "consolidation_test.csv")

    features = ["combined_weight_kg", "combined_volume_m3"]
    target = "status"

    le = LabelEncoder()
    y_train = le.fit_transform(train[target])
    y_test = le.transform(test[target])

    model = RandomForestClassifier(n_estimators=200, random_state=42)
    model.fit(train[features], y_train)

    preds = model.predict(test[features])
    print(classification_report(y_test, preds, target_names=le.classes_))

    joblib.dump({"model": model, "label_encoder": le}, "consolidation_model.joblib")
    print("Saved model to consolidation_model.joblib")

if __name__ == "__main__":
    main()
