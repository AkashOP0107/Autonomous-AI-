import pandas as pd
import joblib

from pathlib import Path
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import IsolationForest

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_FILE = PROJECT_ROOT / "data/prometheus-baseline/live_normal_all_sessions_v2.csv"
MODEL_DIR = PROJECT_ROOT / "models"

MODEL_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
]

print("Loading Prometheus baseline...")

df = pd.read_csv(DATA_FILE)

X = df[FEATURES]

print("Training observations:", len(X))

scaler = StandardScaler()
X_scaled = scaler.fit_transform(X)

model = IsolationForest(
    n_estimators=200,
    contamination="auto",
    random_state=42
)

model.fit(X_scaled)

joblib.dump(
    model,
    MODEL_DIR / "prometheus_anomaly_model_v3.pkl"
)

joblib.dump(
    scaler,
    MODEL_DIR / "prometheus_anomaly_scaler_v3.pkl"
)

joblib.dump(
    FEATURES,
    MODEL_DIR / "prometheus_anomaly_features_v3.pkl"
)

print("\nTraining completed successfully!")
print("Model: models/prometheus_anomaly_model_v3.pkl")
print("Scaler: models/prometheus_anomaly_scaler_v3.pkl")
print("Features: models/prometheus_anomaly_features_v3.pkl")
