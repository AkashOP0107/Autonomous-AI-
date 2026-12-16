import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(
    0, str(PROJECT_ROOT / "ai-engine" / "root-cause-analysis")
)

sys.path.insert(
    0, str(PROJECT_ROOT / "ai-engine" / "prometheus-integration")
)

from prometheus_collector import PrometheusCollector
from rca_engine import analyze_network, display_report


COLLECTION_INTERVAL = 10


def main():

    collector = PrometheusCollector()

    previous_in_errors = None
    previous_out_errors = None

    print("=" * 65)
    print(" PROMETHEUS-BASED AI FAULT PREDICTION AND RCA")
    print("=" * 65)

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

            result = analyze_network(metrics)

            print("\nCollected Prometheus Metrics:")

            for feature, value in metrics.items():
                print(f"{feature}: {value:.4f}")

            display_report(result)

        except KeyboardInterrupt:
            print("\nRCA monitoring stopped.")
            break

        except Exception as error:
            print("\nRCA monitoring error:", error)

        time.sleep(COLLECTION_INTERVAL)


if __name__ == "__main__":
    main()
