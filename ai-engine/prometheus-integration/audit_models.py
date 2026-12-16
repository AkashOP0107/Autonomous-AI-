from pathlib import Path
import joblib
import sklearn
import numpy as np

VERSIONS = ["v2", "v3"]

print("=" * 65)
print("ISOLATION FOREST MODEL AUDIT")
print("=" * 65)
print("Scikit-learn version:", sklearn.__version__)

for version in VERSIONS:
    print("\n" + "=" * 65)
    print(f"MODEL {version.upper()}")
    print("=" * 65)

    files = {
        "model": f"models/prometheus_anomaly_model_{version}.pkl",
        "scaler": f"models/prometheus_anomaly_scaler_{version}.pkl",
        "features": f"models/prometheus_anomaly_features_{version}.pkl",
    }

    objects = {}

    for name, filename in files.items():
        path = Path(filename)
        print(f"\n{name.upper()}: {filename}")

        if not path.exists():
            print("STATUS: MISSING")
            continue

        print("Size:", round(path.stat().st_size / 1024, 2), "KB")

        try:
            objects[name] = joblib.load(path)
            print("STATUS: LOADED")
        except Exception as error:
            print("LOAD ERROR:", error)

    if len(objects) != 3:
        print("INCOMPLETE MODEL SET")
        continue

    model = objects["model"]
    scaler = objects["scaler"]
    features = objects["features"]

    print("\nFEATURES:", list(features))
    print("Feature count:", len(features))

    print("\nMODEL CONFIGURATION:")
    print("Type:", type(model).__name__)
    print("Estimators:", getattr(model, "n_estimators", "N/A"))
    print("Contamination:", getattr(model, "contamination", "N/A"))
    print("Max samples:", getattr(model, "max_samples", "N/A"))
    print("Max features:", getattr(model, "max_features", "N/A"))
    print("Random state:", getattr(model, "random_state", "N/A"))
    print("Model feature count:", getattr(model, "n_features_in_", "N/A"))
    print("Fitted estimators:", len(getattr(model, "estimators_", [])))

    print("\nSCALER CONFIGURATION:")
    print("Type:", type(scaler).__name__)
    print("Scaler feature count:", getattr(scaler, "n_features_in_", "N/A"))
    print("Scaler mean:", getattr(scaler, "mean_", "N/A"))
    print("Scaler scale:", getattr(scaler, "scale_", "N/A"))

    checks = {
        "Model feature count matches feature list":
            getattr(model, "n_features_in_", None) == len(features),
        "Scaler feature count matches feature list":
            getattr(scaler, "n_features_in_", None) == len(features),
        "Model has fitted estimators":
            len(getattr(model, "estimators_", [])) > 0,
        "Feature names are unique":
            len(features) == len(set(features)),
    }

    print("\nCONSISTENCY CHECKS:")
    for check, result in checks.items():
        print(f"{check}: {'PASS' if result else 'FAIL'}")

print("\n" + "=" * 65)
print("TRAINING SCRIPT CONFIGURATION")
print("=" * 65)

for filename in [
    "ai-engine/prometheus-integration/train_prometheus_anomaly.py",
    "ai-engine/prometheus-integration/train_prometheus_anomaly_backup.py",
]:
    path = Path(filename)
    print(f"\n--- {filename} ---")

    if path.exists():
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if any(term in line.lower() for term in [
                "isolationforest", "standardscaler", "contamination",
                "n_estimators", "random_state", "read_csv",
                "joblib.dump", "features", "training"
            ]):
                print(f"{number}: {line}")
    else:
        print("FILE NOT FOUND")

print("\nMODEL AUDIT COMPLETE — NO FILES MODIFIED")
