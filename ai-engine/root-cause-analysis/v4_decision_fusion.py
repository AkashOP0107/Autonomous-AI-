"""V4 decision fusion: XGBoost fault classification + Prometheus V3 anomaly detection."""

from pathlib import Path
import math

import joblib
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = PROJECT_ROOT / "models"

# Load existing trained artifacts. No training or overwriting occurs here.
fault_model = joblib.load(MODEL_DIR / "fault_prediction_model.pkl")
fault_encoder = joblib.load(MODEL_DIR / "fault_label_encoder.pkl")
fault_features = joblib.load(MODEL_DIR / "fault_features.pkl")

anomaly_model = joblib.load(MODEL_DIR / "prometheus_anomaly_model_v3.pkl")
anomaly_scaler = joblib.load(MODEL_DIR / "prometheus_anomaly_scaler_v3.pkl")
anomaly_features = joblib.load(MODEL_DIR / "prometheus_anomaly_features_v3.pkl")


ROOT_CAUSES = {
    "CPU_OVERLOAD": {
        "cause": "Excessive CPU utilization",
        "explanation": "The fault classifier identified possible CPU overload.",
        "actions": [
            "Inspect CPU-intensive processes.",
            "Review network traffic processing.",
            "Identify abnormal workloads.",
            "Continue monitoring CPU utilization.",
        ],
    },
    "MEMORY_OVERLOAD": {
        "cause": "High memory utilization",
        "explanation": "The fault classifier identified possible memory overload.",
        "actions": [
            "Inspect memory-intensive processes.",
            "Check for possible memory leaks.",
            "Review device resource allocation.",
            "Monitor available memory.",
        ],
    },
    "NETWORK_CONGESTION": {
        "cause": "Possible excessive network traffic",
        "explanation": (
            "The fault classifier identified possible network congestion. "
            "Verify interface utilization and link capacity."
        ),
        "actions": [
            "Inspect network traffic patterns.",
            "Identify high-bandwidth applications.",
            "Review interface utilization and link capacity.",
            "Check for packet loss and queue drops.",
        ],
    },
    "PACKET_ERRORS": {
        "cause": "Increased network interface errors",
        "explanation": "The fault classifier identified possible interface errors.",
        "actions": [
            "Inspect interface error counters.",
            "Check network cable connections.",
            "Review interface configuration.",
            "Inspect connected network equipment.",
        ],
    },
    "NORMAL": {
        "cause": "No known fault classified",
        "explanation": "The fault classifier did not identify a known fault.",
        "actions": [
            "Continue network monitoring.",
            "Collect additional telemetry.",
        ],
    },
}


def analyze_network_v4(data: dict) -> dict:
    """Run both models and combine their predictions without changing the models."""

    required_features = set(fault_features) | set(anomaly_features)
    missing = required_features.difference(data)

    if missing:
        raise ValueError(f"Missing telemetry features: {sorted(missing)}")

    for feature in required_features:
        value = float(data[feature])
        if not math.isfinite(value):
            raise ValueError(f"Telemetry feature {feature} must be finite.")
        if value < 0:
            raise ValueError(f"Telemetry feature {feature} cannot be negative.")

    # XGBoost: known fault classification.
    fault_sample = pd.DataFrame(
        [[float(data[name]) for name in fault_features]],
        columns=fault_features,
    )

    encoded_prediction = fault_model.predict(fault_sample)[0]
    predicted_fault = str(
        fault_encoder.inverse_transform([encoded_prediction])[0]
    )

    probabilities = fault_model.predict_proba(fault_sample)[0]
    confidence = float(max(probabilities) * 100)

    # Prometheus V3: four-feature anomaly detection.
    anomaly_sample = pd.DataFrame(
        [[float(data[name]) for name in anomaly_features]],
        columns=anomaly_features,
    )

    scaled_sample = anomaly_scaler.transform(anomaly_sample)
    anomaly_prediction = int(anomaly_model.predict(scaled_sample)[0])
    anomaly_score = float(
        anomaly_model.decision_function(scaled_sample)[0]
    )

    anomaly_status = (
        "ANOMALY" if anomaly_prediction == -1 else "NORMAL"
    )

    # Keep the classifier and anomaly model as the primary signals, while
    # surfacing direct telemetry thresholds as interpretable RCA evidence.
    rule_flags = []
    if float(data["cpu_usage"]) >= 80:
        rule_flags.append("High CPU utilization (>= 80%)")
    if float(data["memory_usage"]) >= 85:
        rule_flags.append("High memory utilization (>= 85%)")
    if float(data["incoming_rate_mbps"]) >= 60:
        rule_flags.append("High incoming traffic (>= 60 Mbps)")
    if float(data["outgoing_rate_mbps"]) >= 50:
        rule_flags.append("High outgoing traffic (>= 50 Mbps)")
    if (
        float(data["incoming_error_delta"]) >= 10
        or float(data["outgoing_error_delta"]) >= 10
    ):
        rule_flags.append("Increased interface error counters (>= 10)")

    # Decision fusion.
    if predicted_fault != "NORMAL" and anomaly_status == "ANOMALY":
        decision = "CONFIRMED_FAULT"
        severity = "HIGH"
        details = ROOT_CAUSES.get(predicted_fault, {
            "cause": f"Classified fault: {predicted_fault}",
            "explanation": "The fault classifier returned a class without a configured RCA entry.",
            "actions": ["Review the telemetry and classifier output.", "Continue monitoring before remediation."],
        })

    elif predicted_fault != "NORMAL":
        decision = "MODEL_FAULT_REVIEW"
        severity = "REVIEW_REQUIRED"
        details = ROOT_CAUSES.get(predicted_fault, {
            "cause": f"Classified fault: {predicted_fault}",
            "explanation": "The fault classifier returned a class without a configured RCA entry.",
            "actions": ["Review the telemetry and classifier output.", "Continue monitoring before remediation."],
        })

    elif anomaly_status == "ANOMALY":
        decision = "UNCLASSIFIED_ANOMALY"
        severity = "REVIEW_REQUIRED"
        details = {
            "cause": "Unclassified telemetry anomaly",
            "explanation": (
                "Prometheus V3 detected unusual telemetry, but XGBoost "
                "did not identify a known fault. Further investigation "
                "is required; this does not by itself establish congestion."
            ),
            "actions": [
                "Inspect recent telemetry changes.",
                "Check interface utilization and error counters.",
                "Compare readings with the device baseline.",
                "Investigate before selecting a corrective action.",
            ],
        }

    else:
        decision = "NORMAL"
        severity = "LOW"
        details = ROOT_CAUSES["NORMAL"]

    if rule_flags and decision == "NORMAL":
        decision = "RULE_REVIEW"
        severity = "REVIEW_REQUIRED"
        details = {
            "cause": "Telemetry threshold requires review",
            "explanation": "No model fault was classified, but direct telemetry thresholds were exceeded.",
            "actions": ["Review the flagged telemetry values.", "Compare with device baselines and recent samples."],
        }

    if rule_flags:
        details = {
            **details,
            "explanation": details["explanation"] + " Rule evidence: " + "; ".join(rule_flags) + ".",
        }

    return {
        "fault_type": decision,
        "predicted_fault_type": predicted_fault,
        "confidence": round(confidence, 2),
        "anomaly_status": anomaly_status,
        "anomaly_score": round(anomaly_score, 6),
        "severity": severity,
        "root_cause": details["cause"],
        "explanation": details["explanation"],
        "rule_flags": rule_flags,
        "recommended_actions": details["actions"],
        "xgboost_fault_type": predicted_fault,
        "xgboost_confidence": round(confidence, 2),
        "prometheus_v3_prediction": anomaly_status,
    }


if __name__ == "__main__":
    test_data = {
        "cpu_usage": 50.0,
        "memory_usage": 50.0,
        "incoming_rate_mbps": 0.005,
        "outgoing_rate_mbps": 0.003,
        "incoming_error_delta": 0.0,
        "outgoing_error_delta": 0.0,
    }

    print(analyze_network_v4(test_data))
