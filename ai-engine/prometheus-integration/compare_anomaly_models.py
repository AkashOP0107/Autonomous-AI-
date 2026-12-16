import pandas as pd
import joblib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

DATA = ROOT / "data/prometheus-baseline/live_normal_all_sessions_v2.csv"
MODEL_DIR = ROOT / "models"

FEATURES = joblib.load(MODEL_DIR / "prometheus_anomaly_features_v2.pkl")
df = pd.read_csv(DATA)

X = df[FEATURES]

for version in ["v2", "v3"]:
    model = joblib.load(MODEL_DIR / f"prometheus_anomaly_model_{version}.pkl")
    scaler = joblib.load(MODEL_DIR / f"prometheus_anomaly_scaler_{version}.pkl")

    predictions = model.predict(scaler.transform(X))
    df[f"{version}_prediction"] = [
        "NORMAL" if p == 1 else "ANOMALY"
        for p in predictions
    ]

    print(f"\n========== ISOLATION FOREST {version.upper()} ==========")
    print(df[f"{version}_prediction"].value_counts())
    print("\nSession-wise predictions:")
    print(pd.crosstab(df["source_session"], df[f"{version}_prediction"]))

print("\n========== MODEL COMPARISON ==========")
print(pd.crosstab(df["v2_prediction"], df["v3_prediction"]))

print("\nComparison completed.")
