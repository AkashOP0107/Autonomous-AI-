import csv
import time
from pathlib import Path
from datetime import datetime, timezone

from prometheus_collector import PrometheusCollector


# Project paths
PROJECT_ROOT = Path(__file__).resolve().parents[2]

OUTPUT_DIR = PROJECT_ROOT / "data" / "prometheus-baseline"
OUTPUT_FILE = OUTPUT_DIR / "live_telemetry_brave_accel_off.csv"
COLLECTION_INTERVAL = 10

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]

COLUMNS = ["timestamp"] + FEATURES + ["observation_status"]


def main():

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    collector = PrometheusCollector()

    file_exists = OUTPUT_FILE.exists()

    previous_in_errors = None
    previous_out_errors = None

    print("=" * 65)
    print(" PROMETHEUS LIVE TELEMETRY BASELINE COLLECTOR")
    print("=" * 65)

    print("Output:", OUTPUT_FILE)
    print("Collection interval:", COLLECTION_INTERVAL, "seconds")
    print("Interface: eth0")
    print("\nStarting collection...")

    try:

        with open(OUTPUT_FILE, "a", newline="") as file:

            writer = csv.DictWriter(
                file,
                fieldnames=COLUMNS
            )

            if not file_exists or OUTPUT_FILE.stat().st_size == 0:
                writer.writeheader()

            while True:

                try:

                    metrics = collector.collect()

                    current_in_errors = metrics["incoming_error_delta"]
                    current_out_errors = metrics["outgoing_error_delta"]

                    if previous_in_errors is None:
                        metrics["incoming_error_delta"] = 0
                        metrics["outgoing_error_delta"] = 0

                    else:
                        metrics["incoming_error_delta"] = max(
                            0, current_in_errors - previous_in_errors
                        )

                        metrics["outgoing_error_delta"] = max(
                            0, current_out_errors - previous_out_errors
                        )

                    previous_in_errors = current_in_errors
                    previous_out_errors = current_out_errors

                    row = {
                        "timestamp": datetime.now(
                            timezone.utc
                        ).isoformat(),

                        **metrics,

                        "observation_status": "UNVERIFIED"
                    }

                    writer.writerow(row)
                    file.flush()

                    print("\nTelemetry recorded:")

                    for feature in FEATURES:
                        print(f"{feature}: {metrics[feature]:.4f}")

                    print("Status: UNVERIFIED")
                    print("Saved successfully.")

                except Exception as error:

                    print("\nCollection error:", error)

                time.sleep(COLLECTION_INTERVAL)

    except KeyboardInterrupt:

        print("\n\nBaseline collection stopped.")
        print("Data saved at:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
