import os
import joblib
import pandas as pd

MODEL_PATH = "models/fault_prediction_model.pkl"
ENCODER_PATH = "models/fault_label_encoder.pkl"

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_bytes",
    "outgoing_bytes",
    "incoming_errors",
    "outgoing_errors"
]


def load_models():
    model = joblib.load(MODEL_PATH)
    encoder = joblib.load(ENCODER_PATH)
    return model, encoder


def predict_fault(model, encoder, metrics):
    input_data = pd.DataFrame([metrics], columns=FEATURES)

    prediction = model.predict(input_data)[0]
    probabilities = model.predict_proba(input_data)[0]

    fault_type = encoder.inverse_transform([prediction])[0]
    confidence = max(probabilities) * 100

    return fault_type, confidence


def main():
    print("=" * 55)
    print(" AUTONOMOUS NETWORK AI - FAULT PREDICTION SYSTEM")
    print("=" * 55)

    model, encoder = load_models()

    test_scenarios = {
        "Normal Network": [15, 45, 500000, 450000, 0, 0],
        "CPU Overload": [95, 50, 500000, 450000, 0, 0],
        "Memory Overload": [30, 95, 500000, 450000, 0, 0],
        "Packet Errors": [30, 50, 500000, 450000, 100, 80],
        "Network Congestion": [40, 65, 9500000, 9000000, 5, 5]
    }

    for scenario, values in test_scenarios.items():
        metrics = dict(zip(FEATURES, values))

        fault_type, confidence = predict_fault(
            model, encoder, metrics
        )

        print("\nScenario:", scenario)
        print("Predicted Fault:", fault_type)
        print(f"Confidence: {confidence:.2f}%")

        if fault_type == "NORMAL":
            print("Status: Network operating normally")
        else:
            print("Status: Network fault detected")

        print("-" * 55)


if __name__ == "__main__":
    main()
