import pandas as pd
import joblib

from pathlib import Path
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler


# ==========================================
# CONFIGURATION
# ==========================================

DATA_PATH = Path(
    "data/processed/network_telemetry_processed.csv"
)

MODEL_DIR = Path("models")
MODEL_DIR.mkdir(parents=True, exist_ok=True)

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]


# ==========================================
# LOAD DATA
# ==========================================

def load_data():

    df = pd.read_csv(DATA_PATH)

    if len(df) < 10:
        raise ValueError(
            "Insufficient telemetry records for anomaly detection."
        )

    if df[FEATURES].isnull().any().any():
        raise ValueError("Missing feature values detected.")

    return df


# ==========================================
# TRAIN ANOMALY DETECTOR
# ==========================================

def train_model(df):

    X = df[FEATURES].copy()

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = IsolationForest(
        n_estimators=100,
        contamination=0.10,
        random_state=42
    )

    model.fit(X_scaled)

    predictions = model.predict(X_scaled)

    scores = model.decision_function(X_scaled)

    df["anomaly_prediction"] = predictions
    df["anomaly_score"] = scores

    df["anomaly_status"] = df[
        "anomaly_prediction"
    ].map({
        1: "NORMAL",
        -1: "ANOMALY"
    })

    return model, scaler, df


# ==========================================
# SAVE MODEL
# ==========================================

def save_model(model, scaler):

    joblib.dump(
        model,
        MODEL_DIR / "anomaly_model.pkl"
    )

    joblib.dump(
        scaler,
        MODEL_DIR / "anomaly_scaler.pkl"
    )

    joblib.dump(
        FEATURES,
        MODEL_DIR / "anomaly_features.pkl"
    )


# ==========================================
# MAIN
# ==========================================

def main():

    print("=" * 55)
    print(" AUTONOMOUS NETWORK AI - ANOMALY DETECTION")
    print("=" * 55)

    print("\nLoading processed telemetry...")

    df = load_data()

    print("Records loaded:", len(df))

    print("\nTraining Isolation Forest...")

    model, scaler, results = train_model(df)

    save_model(model, scaler)

    output_path = Path(
        "data/processed/network_anomaly_results.csv"
    )

    results.to_csv(output_path, index=False)

    total_anomalies = (
        results["anomaly_status"] == "ANOMALY"
    ).sum()

    total_normal = (
        results["anomaly_status"] == "NORMAL"
    ).sum()

    print("\nANOMALY DETECTION RESULTS")
    print("-" * 40)

    print("Total records:", len(results))
    print("Normal records:", total_normal)
    print("Anomalies detected:", total_anomalies)

    print("\nLatest results:")
    print(
        results[
            [
                "collected_at",
                "cpu_usage",
                "memory_usage",
                "anomaly_status",
                "anomaly_score"
            ]
        ].tail(10).to_string(index=False)
    )

    print("\nSaved model: models/anomaly_model.pkl")
    print("Saved scaler: models/anomaly_scaler.pkl")
    print("Saved results:", output_path)

    print("\nAnomaly detection training completed!")


if __name__ == "__main__":
    main()

