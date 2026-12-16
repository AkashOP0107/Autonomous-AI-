import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(42)

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]

records = []


def add_samples(fault_type, count, ranges):
    for _ in range(count):
        row = {
            feature: rng.uniform(low, high)
            for feature, (low, high) in ranges.items()
        }

        row["fault_type"] = fault_type
        records.append(row)


# Normal network conditions
add_samples("NORMAL", 500, {
    "cpu_usage": (5, 65),
    "memory_usage": (30, 75),
    "incoming_rate_mbps": (0.01, 20),
    "outgoing_rate_mbps": (0.01, 15),
    "incoming_error_delta": (0, 2),
    "outgoing_error_delta": (0, 2)
})

# CPU overload
add_samples("CPU_OVERLOAD", 150, {
    "cpu_usage": (80, 100),
    "memory_usage": (40, 90),
    "incoming_rate_mbps": (0.1, 25),
    "outgoing_rate_mbps": (0.1, 20),
    "incoming_error_delta": (0, 5),
    "outgoing_error_delta": (0, 5)
})

# Memory overload
add_samples("MEMORY_OVERLOAD", 150, {
    "cpu_usage": (20, 85),
    "memory_usage": (85, 100),
    "incoming_rate_mbps": (0.1, 20),
    "outgoing_rate_mbps": (0.1, 15),
    "incoming_error_delta": (0, 5),
    "outgoing_error_delta": (0, 5)
})

# Packet errors
add_samples("PACKET_ERRORS", 150, {
    "cpu_usage": (10, 75),
    "memory_usage": (30, 85),
    "incoming_rate_mbps": (0.1, 25),
    "outgoing_rate_mbps": (0.1, 20),
    "incoming_error_delta": (10, 100),
    "outgoing_error_delta": (10, 100)
})

# Network congestion
add_samples("NETWORK_CONGESTION", 150, {
    "cpu_usage": (30, 90),
    "memory_usage": (40, 90),
    "incoming_rate_mbps": (60, 150),
    "outgoing_rate_mbps": (50, 120),
    "incoming_error_delta": (0, 10),
    "outgoing_error_delta": (0, 10)
})


df = pd.DataFrame(records)

df["fault_label"] = df["fault_type"].astype("category").cat.codes

df = df.sample(
    frac=1,
    random_state=42
).reset_index(drop=True)

output_path = Path(
    "data/processed/network_fault_dataset.csv"
)

output_path.parent.mkdir(
    parents=True,
    exist_ok=True
)

df.to_csv(output_path, index=False)

print("=" * 55)
print("NEW NETWORK FAULT DATASET")
print("=" * 55)

print("\nDataset shape:", df.shape)

print("\nFeatures:")
print(FEATURES)

print("\nFault distribution:")
print(df["fault_type"].value_counts())

print("\nStatistical summary:")
print(df[FEATURES].describe().round(3))

print("\nSaved:", output_path)
print("\nDataset generation completed!")
