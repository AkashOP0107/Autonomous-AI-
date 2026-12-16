import pandas as pd
import numpy as np
from pathlib import Path

BASE = Path("data/prometheus-baseline/live_normal_all_sessions_v2.csv")
OUTPUT = Path("data/fault-simulation/simulated_fault_telemetry_v2.csv")

rng = np.random.default_rng(42)

baseline = pd.read_csv(BASE)

features = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]

records = []

# NORMAL: sample actual telemetry
normal = baseline.sample(n=200, replace=True, random_state=42)

for _, row in normal.iterrows():
    record = row[features].to_dict()
    record["fault_type"] = "NORMAL"
    record["source"] = "REAL_BASELINE_SAMPLED"
    records.append(record)

# CPU overload
for _ in range(100):
    record = baseline.sample(n=1, random_state=int(rng.integers(100000))).iloc[0][features].to_dict()
    record["cpu_usage"] = round(float(rng.uniform(70, 95)), 2)
    record["fault_type"] = "CPU_OVERLOAD"
    record["source"] = "SIMULATED"
    records.append(record)

# Memory overload
for _ in range(100):
    record = baseline.sample(n=1, random_state=int(rng.integers(100000))).iloc[0][features].to_dict()
    record["memory_usage"] = round(float(rng.uniform(80, 95)), 2)
    record["fault_type"] = "MEMORY_OVERLOAD"
    record["source"] = "SIMULATED"
    records.append(record)

# Network congestion
for _ in range(100):
    record = baseline.sample(n=1, random_state=int(rng.integers(100000))).iloc[0][features].to_dict()
    record["incoming_rate_mbps"] = round(float(rng.uniform(0.05, 0.15)), 5)
    record["outgoing_rate_mbps"] = round(float(rng.uniform(0.03, 0.12)), 5)
    record["fault_type"] = "NETWORK_CONGESTION"
    record["source"] = "SIMULATED"
    records.append(record)

# Packet errors: four model features remain normal
for _ in range(100):
    record = baseline.sample(n=1, random_state=int(rng.integers(100000))).iloc[0][features].to_dict()
    record["incoming_error_delta"] = int(rng.integers(20, 51))
    record["outgoing_error_delta"] = int(rng.integers(20, 51))
    record["fault_type"] = "PACKET_ERRORS"
    record["source"] = "SIMULATED"
    records.append(record)

df = pd.DataFrame(records)
df.insert(0, "timestamp", pd.Timestamp.now().isoformat())
df = df.sample(frac=1, random_state=42).reset_index(drop=True)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT, index=False)

print("SIMULATOR V2 COMPLETED")
print("Total observations:", len(df))
print("\nCategory distribution:")
print(df["fault_type"].value_counts())
print("\nDataset saved:", OUTPUT)
print("\nMissing values:")
print(df.isnull().sum())
