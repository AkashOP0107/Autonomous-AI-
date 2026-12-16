import json
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone

import pandas as pd
import joblib


# Configuration
PROMETHEUS_URL = "http://127.0.0.1:9090"
INTERFACE = "eth0"
COLLECTION_INTERVAL = 10

MODEL_PATH = "models/fault_prediction_model.pkl"
ENCODER_PATH = "models/fault_label_encoder.pkl"

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]


class PrometheusCollector:

    def query(self, promql):
        params = urllib.parse.urlencode({"query": promql})
        url = f"{PROMETHEUS_URL}/api/v1/query?{params}"

        request = urllib.request.Request(
            url,
            headers={"Accept": "application/json"}
        )

        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read())

        if result["status"] != "success":
            raise RuntimeError("Prometheus query failed")

        return result["data"]["result"]

    def get_value(self, promql):
        result = self.query(promql)

        if not result:
            raise ValueError(f"No metric data: {promql}")

        return float(result[0]["value"][1])

    def collect(self):

        cpu_idle = self.get_value(
            'avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))'
        )

        cpu_usage = max(0, min(100, (1 - cpu_idle) * 100))

        memory_available = self.get_value(
            'node_memory_MemAvailable_bytes'
        )

        memory_total = self.get_value(
            'node_memory_MemTotal_bytes'
        )

        memory_usage = (
            (1 - memory_available / memory_total) * 100
            if memory_total > 0 else 0
        )

        incoming_rate = self.get_value(
            f'rate(node_network_receive_bytes_total{{device="{INTERFACE}"}}[1m])'
        )

        outgoing_rate = self.get_value(
            f'rate(node_network_transmit_bytes_total{{device="{INTERFACE}"}}[1m])'
        )

        incoming_errors = self.get_value(
            f'node_network_receive_errs_total{{device="{INTERFACE}"}}'
        )

        outgoing_errors = self.get_value(
            f'node_network_transmit_errs_total{{device="{INTERFACE}"}}'
        )

        return {
            "cpu_usage": cpu_usage,
            "memory_usage": memory_usage,
            "incoming_rate_mbps": incoming_rate * 8 / 1_000_000,
            "outgoing_rate_mbps": outgoing_rate * 8 / 1_000_000,
            "incoming_error_delta": incoming_errors,
            "outgoing_error_delta": outgoing_errors
        }


def main():

    collector = PrometheusCollector()

    model = joblib.load(MODEL_PATH)
    encoder = joblib.load(ENCODER_PATH)

    previous_in_errors = None
    previous_out_errors = None

    print("=" * 65)
    print(" PROMETHEUS-BASED AI NETWORK FAULT MONITOR")
    print("=" * 65)
    print("Interface:", INTERFACE)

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

            input_data = pd.DataFrame(
                [[metrics[feature] for feature in FEATURES]],
                columns=FEATURES
            )

            prediction = model.predict(input_data)[0]
            probabilities = model.predict_proba(input_data)[0]

            fault = encoder.inverse_transform([prediction])[0]
            confidence = max(probabilities) * 100

            print("\nTimestamp:", datetime.now(timezone.utc).isoformat())

            for feature, value in metrics.items():
                print(f"{feature}: {value:.4f}")

            print("\nPredicted condition:", fault)
            print(f"Model confidence: {confidence:.2f}%")

            if fault == "NORMAL":
                print("Status: NORMAL")
            else:
                print("Status: FAULT DETECTED")

            print("-" * 65)

        except Exception as error:
            print("\nMonitoring error:", error)

        time.sleep(COLLECTION_INTERVAL)


if __name__ == "__main__":
    main()
