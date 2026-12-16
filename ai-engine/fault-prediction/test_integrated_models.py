import joblib
import pandas as pd

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]

# Load models
fault_model = joblib.load(
    "models/fault_prediction_model.pkl"
)

fault_encoder = joblib.load(
    "models/fault_label_encoder.pkl"
)

anomaly_model = joblib.load(
    "models/anomaly_model.pkl"
)

anomaly_scaler = joblib.load(
    "models/anomaly_scaler.pkl"
)

fault_features = joblib.load(
    "models/fault_features.pkl"
)

anomaly_features = joblib.load(
    "models/anomaly_features.pkl"
)

# Verify feature compatibility
assert fault_features == anomaly_features
assert fault_features == FEATURES

# Test scenarios
scenarios = {
    "Normal Network": [20, 50, 5, 4, 0, 0],
    "CPU Overload": [95, 60, 5, 4, 0, 0],
    "Memory Overload": [40, 95, 5, 4, 0, 0],
    "Packet Errors": [40, 60, 5, 4, 80, 70],
    "Network Congestion": [65, 70, 120, 100, 1, 1]
}

print("=" * 65)
print("INTEGRATED NETWORK AI MODEL TEST")
print("=" * 65)

for name, values in scenarios.items():

    sample = pd.DataFrame(
        [values],
        columns=FEATURES
    )

    fault_prediction = fault_model.predict(sample)[0]

    fault_name = fault_encoder.inverse_transform(
        [fault_prediction]
    )[0]

    fault_probabilities = fault_model.predict_proba(sample)[0]

    confidence = max(fault_probabilities) * 100

    anomaly_input = anomaly_scaler.transform(sample)

    anomaly_prediction = anomaly_model.predict(
        anomaly_input
    )[0]

    anomaly_status = (
        "ANOMALY" if anomaly_prediction == -1
        else "NORMAL"
    )

    print(f"\nScenario: {name}")
    print(f"Predicted fault: {fault_name}")
    print(f"Prediction confidence: {confidence:.2f}%")
    print(f"Anomaly status: {anomaly_status}")

print("\nIntegrated model testing completed!")

