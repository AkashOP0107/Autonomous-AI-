from pathlib import Path
import pandas as pd
import numpy as np

FILES = {
    "Combined normal baseline": "data/prometheus-baseline/live_normal_all_sessions_v2.csv",
    "Fault simulation V2": "data/fault-simulation/simulated_fault_telemetry_v2.csv",
}

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta",
]

for title, filename in FILES.items():
    path = Path(filename)
    print("\n" + "=" * 65)
    print(title)
    print("=" * 65)

    if not path.exists():
        print(f"FILE MISSING: {path}")
        continue

    df = pd.read_csv(path)
    print(f"File: {path}")
    print(f"Rows: {len(df)}")
    print(f"Columns: {list(df.columns)}")

    missing_features = [f for f in FEATURES if f not in df.columns]
    print(f"\nMissing required features: {missing_features}")

    if missing_features:
        continue

    numeric = df[FEATURES].apply(pd.to_numeric, errors="coerce")

    print("\nMissing values:")
    print(numeric.isna().sum().to_string())

    print("\nInfinite values:")
    print(np.isinf(numeric).sum().to_string())

    print("\nFeature statistics:")
    print(numeric.describe().round(5).to_string())

    print("\nZero-variance features:")
    print(numeric.nunique().loc[lambda x: x <= 1].to_string())

    print("\nDuplicate feature rows:")
    print(numeric.duplicated().sum())

    if "fault_type" in df.columns:
        print("\nFault distribution:")
        print(df["fault_type"].value_counts(dropna=False).to_string())

    if "source_session" in df.columns:
        print("\nSource session distribution:")
        print(df["source_session"].value_counts(dropna=False).to_string())

    if "observation_status" in df.columns:
        print("\nObservation status:")
        print(df["observation_status"].value_counts(dropna=False).to_string())

    print("\nInvalid numeric rows:", numeric.isna().any(axis=1).sum())

print("\n" + "=" * 65)
print("DATASET AUDIT FINISHED — NO FILES MODIFIED")
print("=" * 65)
