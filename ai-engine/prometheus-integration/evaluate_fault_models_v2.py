import pandas as pd
import joblib
from pathlib import Path
from sklearn.metrics import classification_report, confusion_matrix

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/fault-simulation/simulated_fault_telemetry_v2.csv"
MODEL_DIR = ROOT / "models"
OUTPUT = ROOT / "data/fault-simulation/model_evaluation_report_v2.txt"

df = pd.read_csv(DATA)

FEATURES = joblib.load(MODEL_DIR / "prometheus_anomaly_features_v2.pkl")
X = df[FEATURES]
y_true = df["fault_type"].apply(
    lambda x: "NORMAL" if x == "NORMAL" else "ANOMALY"
)

reports = []

for version in ["v2", "v3"]:
    model = joblib.load(MODEL_DIR / f"prometheus_anomaly_model_{version}.pkl")
    scaler = joblib.load(MODEL_DIR / f"prometheus_anomaly_scaler_{version}.pkl")

    predictions = model.predict(scaler.transform(X))
    y_pred = ["NORMAL" if p == 1 else "ANOMALY" for p in predictions]

    report = classification_report(
        y_true, y_pred,
        labels=["NORMAL", "ANOMALY"],
        zero_division=0
    )

    matrix = confusion_matrix(
        y_true, y_pred,
        labels=["NORMAL", "ANOMALY"]
    )

    reports.append(f"\n========== MODEL {version.upper()} ==========\n")
    reports.append(report)
    reports.append("\nConfusion Matrix:\n")
    reports.append(str(matrix))

    df[f"{version}_prediction"] = y_pred

    reports.append("\nCategory-wise anomaly detection:\n")
    reports.append(
        str(pd.crosstab(df["fault_type"], df[f"{version}_prediction"]))
    )

    reports.append(
        "\nFault-category detection rates:\n"
    )

    for category in sorted(df["fault_type"].unique()):
        subset = df[df["fault_type"] == category]
        detected = (subset[f"{version}_prediction"] == "ANOMALY").sum()
        reports.append(
            f"{category}: {detected}/{len(subset)} "
            f"({detected / len(subset) * 100:.2f}%)\n"
        )

result = "\n".join(reports)
print(result)

OUTPUT.write_text(result)
print("\nReport saved:", OUTPUT)
