"""
train_compatibility.py — Cargo compatibility classifier (APPROVED / CONDITIONAL / REJECTED).

Uses SYNTHETIC data (04_AI_DATA/compatibility/compatibility_*.csv), which was generated with
transparent rule-based logic (see README.md). Treat this as a baseline / pipeline-validation
model — the real value-add in your report is showing the RULE ENGINE (interpretable), with this
ML model as an optional "learn the rules from data" comparison experiment (see EXPERIMENTS.md
in 09_DOCUMENTATION/).

Install: pip install scikit-learn pandas
Usage: python train_compatibility.py
"""
import pandas as pd
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
import joblib

BASE = Path(__file__).resolve().parents[1] / "04_AI_DATA" / "compatibility"

def main():
    train = pd.read_csv(BASE / "compatibility_train.csv")
    test = pd.read_csv(BASE / "compatibility_test.csv")

    features = ["temperature_conflict", "hazard_conflict", "expiry_risk",
                "fragility_a_num", "fragility_b_num"]
    target = "compatibility_decision"

    X_train, y_train = train[features].astype(int, errors="ignore"), train[target]
    X_test, y_test = test[features].astype(int, errors="ignore"), test[target]

    model = RandomForestClassifier(n_estimators=200, random_state=42, class_weight="balanced")
    model.fit(X_train, y_train)

    preds = model.predict(X_test)
    print(classification_report(y_test, preds))

    joblib.dump(model, "compatibility_model.joblib")
    print("Saved model to compatibility_model.joblib")

if __name__ == "__main__":
    main()
