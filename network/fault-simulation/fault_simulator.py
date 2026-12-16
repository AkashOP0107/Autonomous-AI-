import csv
import random
from datetime import datetime
from pathlib import Path

OUTPUT_DIR = Path("data/fault-simulation")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = OUTPUT_DIR / "simulated_fault_telemetry.csv"

SCENARIOS = {
    "NORMAL": {
        "cpu_usage": (10, 35),
        "memory_usage": (35, 55),
        "incoming_rate_mbps": (5, 15),
        "outgoing_rate_mbps": (3, 10),
        "incoming_error_delta": (0, 2),
        "outgoing_error_delta": (0, 2),
    },
    "CPU_OVERLOAD": {
        "cpu_usage": (80, 95),
        "memory_usage": (40, 65),
        "incoming_rate_mbps": (5, 15),
        "outgoing_rate_mbps": (3, 10),
        "incoming_error_delta": (0, 2),
        "outgoing_error_delta": (0, 2),
    },
    "MEMORY_OVERLOAD": {
        "cpu_usage": (20, 50),
        "memory_usage": (85, 95),
        "incoming_rate_mbps": (5, 15),
        "outgoing_rate_mbps": (3, 10),
        "incoming_error_delta": (0, 2),
        "outgoing_error_delta": (0, 2),
    },
    "NETWORK_CONGESTION": {
        "cpu_usage": (20, 60),
        "memory_usage": (40, 65),
        "incoming_rate_mbps": (80, 100),
        "outgoing_rate_mbps": (60, 90),
        "incoming_error_delta": (0, 5),
        "outgoing_error_delta": (0, 5),
    },
    "PACKET_ERRORS": {
        "cpu_usage": (20, 50),
        "memory_usage": (40, 65),
        "incoming_rate_mbps": (5, 15),
        "outgoing_rate_mbps": (3, 10),
        "incoming_error_delta": (20, 50),
        "outgoing_error_delta": (20, 50),
    },
}

def generate_observation(fault_type):
    scenario = SCENARIOS[fault_type]

    return {
        "timestamp": datetime.now().isoformat(),
        "cpu_usage": round(random.uniform(*scenario["cpu_usage"]), 2),
        "memory_usage": round(random.uniform(*scenario["memory_usage"]), 2),
        "incoming_rate_mbps": round(random.uniform(*scenario["incoming_rate_mbps"]), 4),
        "outgoing_rate_mbps": round(random.uniform(*scenario["outgoing_rate_mbps"]), 4),
        "incoming_error_delta": random.randint(*scenario["incoming_error_delta"]),
        "outgoing_error_delta": random.randint(*scenario["outgoing_error_delta"]),
        "fault_type": fault_type,
        "source": "SIMULATED",
    }

def main():
    observations_per_scenario = 100
    records = []

    for fault_type in SCENARIOS:
        for _ in range(observations_per_scenario):
            records.append(generate_observation(fault_type))

    random.shuffle(records)

    with open(OUTPUT_FILE, "w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    print("Fault simulation completed!")
    print("Total observations:", len(records))
    print("Output:", OUTPUT_FILE)

    for fault_type in SCENARIOS:
        count = sum(r["fault_type"] == fault_type for r in records)
        print(f"{fault_type}: {count}")

if __name__ == "__main__":
    main()
