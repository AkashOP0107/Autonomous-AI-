import pandas as pd
import joblib

from pathlib import Path
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

DATA_PATH = Path(
    "data/processed/network_fault_dataset.csv"
)

MODEL_DIR = Path("models")
MODEL_DIR.mkdir(exist_ok=True)

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]


def main():

    print("=" * 60)
    print(" ISOLATION FOREST - NORMAL BASELINE TRAINING")
    print("=" * 60)

    df = pd.read_csv(DATA_PATH)

    # Train using only normal network observations
    normal_df = df[
        df["fault_type"] == "NORMAL"
    ].copy()

    if len(normal_df) < 50:
        raise ValueError(
            "Insufficient normal training records."
        )

    X_normal = normal_df[FEATURES]

    print("\nNormal training records:", len(X_normal))

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_normal)

    model = IsolationForest(
        n_estimators=150,
        contamination=0.05,
        random_state=42
    )

    model.fit(X_scaled)

    # Evaluate on the complete synthetic dataset
    X_all = df[FEATURES]
    X_all_scaled = scaler.transform(X_all)

    predictions = model.predict(X_all_scaled)

    results = df.copy()

    results["anomaly_prediction"] = predictions

    results["anomaly_status"] = [
        "NORMAL" if value == 1 else "ANOMALY"
        for value in predictions
    ]

    results["anomaly_score"] = (
        model.decision_function(X_all_scaled)
    )

    # Save model and preprocessing objects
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

    output_path = Path(
        "data/processed/network_anomaly_results.csv"
    )

    results.to_csv(output_path, index=False)

    print("\nANOMALY DISTRIBUTION")
    print(results["anomaly_status"].value_counts())

    print("\nDistribution by actual synthetic class:")

    print(
        pd.crosstab(
            results["fault_type"],
            results["anomaly_status"]
        )
    )

    print("\nSaved model: models/anomaly_model.pkl")
    print("Saved scaler: models/anomaly_scaler.pkl")
    print("Saved results:", output_path)

    print("\nAnomaly baseline training completed!")


if __name__ == "__main__":
    main()

