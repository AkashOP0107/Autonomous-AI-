import os
import numpy as np
import pandas as pd

from datetime import datetime
from pathlib import Path

OUTPUT_DIR = Path("data/processed")
OUTPUT_FILE = OUTPUT_DIR / "network_fault_dataset.csv"

np.random.seed(42)


def generate_normal_data(samples=500):

    data = []

    for _ in range(samples):

        cpu = np.random.uniform(5, 65)
        memory = np.random.uniform(35, 80)

        incoming_errors = np.random.poisson(0.5)
        outgoing_errors = np.random.poisson(0.5)

        incoming_bytes = np.random.randint(100000, 5000000)
        outgoing_bytes = np.random.randint(100000, 5000000)

        data.append({
            "cpu_usage": cpu,
            "memory_usage": memory,
            "incoming_bytes": incoming_bytes,
            "outgoing_bytes": outgoing_bytes,
            "incoming_errors": incoming_errors,
            "outgoing_errors": outgoing_errors,
            "fault_type": "NORMAL",
            "fault_label": 0
        })

    return data


def generate_cpu_faults(samples=150):

    data = []

    for _ in range(samples):

        data.append({
            "cpu_usage": np.random.uniform(90, 100),
            "memory_usage": np.random.uniform(60, 90),
            "incoming_bytes": np.random.randint(100000, 5000000),
            "outgoing_bytes": np.random.randint(100000, 5000000),
            "incoming_errors": np.random.randint(0, 5),
            "outgoing_errors": np.random.randint(0, 5),
            "fault_type": "CPU_OVERLOAD",
            "fault_label": 1
        })

    return data


def generate_memory_faults(samples=150):

    data = []

    for _ in range(samples):

        data.append({
            "cpu_usage": np.random.uniform(20, 75),
            "memory_usage": np.random.uniform(92, 100),
            "incoming_bytes": np.random.randint(100000, 5000000),
            "outgoing_bytes": np.random.randint(100000, 5000000),
            "incoming_errors": np.random.randint(0, 5),
            "outgoing_errors": np.random.randint(0, 5),
            "fault_type": "MEMORY_OVERLOAD",
            "fault_label": 1
        })

    return data


def generate_packet_error_faults(samples=150):

    data = []

    for _ in range(samples):

        data.append({
            "cpu_usage": np.random.uniform(20, 80),
            "memory_usage": np.random.uniform(40, 85),
            "incoming_bytes": np.random.randint(100000, 5000000),
            "outgoing_bytes": np.random.randint(100000, 5000000),
            "incoming_errors": np.random.randint(20, 100),
            "outgoing_errors": np.random.randint(20, 100),
            "fault_type": "PACKET_ERRORS",
            "fault_label": 1
        })

    return data


def generate_network_congestion(samples=150):

    data = []

    for _ in range(samples):

        data.append({
            "cpu_usage": np.random.uniform(75, 95),
            "memory_usage": np.random.uniform(75, 95),
            "incoming_bytes": np.random.randint(8000000, 20000000),
            "outgoing_bytes": np.random.randint(8000000, 20000000),
            "incoming_errors": np.random.randint(5, 20),
            "outgoing_errors": np.random.randint(5, 20),
            "fault_type": "NETWORK_CONGESTION",
            "fault_label": 1
        })

    return data


def main():

    print("=" * 55)
    print(" AUTONOMOUS NETWORK AI - FAULT SIMULATOR")
    print("=" * 55)

    dataset = []

    print("\nGenerating normal network samples...")
    dataset.extend(generate_normal_data())

    print("Generating CPU overload scenarios...")
    dataset.extend(generate_cpu_faults())

    print("Generating memory overload scenarios...")
    dataset.extend(generate_memory_faults())

    print("Generating packet error scenarios...")
    dataset.extend(generate_packet_error_faults())

    print("Generating network congestion scenarios...")
    dataset.extend(generate_network_congestion())

    df = pd.DataFrame(dataset)

    df = df.sample(frac=1, random_state=42).reset_index(drop=True)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    df.to_csv(OUTPUT_FILE, index=False)

    print("\nDataset generation completed.")
    print("Total samples:", len(df))

    print("\nFault distribution:")
    print(df["fault_type"].value_counts())

    print("\nDataset saved to:", OUTPUT_FILE)

    print("\nGenerated at:", datetime.now())


if __name__ == "__main__":
    main()

