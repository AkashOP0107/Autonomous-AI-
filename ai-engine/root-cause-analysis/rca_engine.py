from pathlib import Path
import joblib
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = PROJECT_ROOT / "models"

# ==========================================
# LOAD TRAINED MODELS
# ==========================================

fault_model = joblib.load(
    MODEL_DIR / "fault_prediction_model.pkl"
)

fault_encoder = joblib.load(
    MODEL_DIR / "fault_label_encoder.pkl"
)

anomaly_model = joblib.load(
    MODEL_DIR / "anomaly_model.pkl"
)

anomaly_scaler = joblib.load(
    MODEL_DIR / "anomaly_scaler.pkl"
)

FEATURES = joblib.load(
    MODEL_DIR / "fault_features.pkl"
)


# ==========================================
# ROOT CAUSE KNOWLEDGE BASE
# ==========================================

ROOT_CAUSES = {

    "CPU_OVERLOAD": {
        "severity": "HIGH",
        "cause": "Excessive CPU utilization",
        "explanation": (
            "The network device is experiencing "
            "high processor utilization."
        ),
        "actions": [
            "Inspect CPU-intensive processes.",
            "Review network traffic processing.",
            "Identify abnormal workloads.",
            "Monitor CPU utilization."
        ]
    },

    "MEMORY_OVERLOAD": {
        "severity": "HIGH",
        "cause": "High memory utilization",
        "explanation": (
            "The device is consuming an unusually "
            "large amount of available memory."
        ),
        "actions": [
            "Inspect memory-intensive processes.",
            "Check for possible memory leaks.",
            "Review device resource allocation.",
            "Monitor available memory."
        ]
    },

    "NETWORK_CONGESTION": {
        "severity": "HIGH",
        "cause": "Excessive network traffic",
        "explanation": (
            "Incoming or outgoing traffic indicates "
            "possible network congestion."
        ),
        "actions": [
            "Inspect network traffic patterns.",
            "Identify high-bandwidth applications.",
            "Review interface utilization.",
            "Consider traffic prioritization."
        ]
    },

    "PACKET_ERRORS": {
        "severity": "MEDIUM",
        "cause": "Increased network interface errors",
        "explanation": (
            "The interface is reporting increased "
            "packet error counters."
        ),
        "actions": [
            "Inspect interface error counters.",
            "Check network cable connections.",
            "Review interface configuration.",
            "Inspect connected network equipment."
        ]
    },

    "NORMAL": {
        "severity": "LOW",
        "cause": "No fault classified by XGBoost",
        "explanation": (
            "The fault prediction model classified "
            "the current observation as normal."
        ),
        "actions": [
            "Continue network monitoring.",
            "Collect additional telemetry."
        ]
    }
}


# ==========================================
# ROOT CAUSE ANALYSIS
# ==========================================

def analyze_network(data):

    sample = pd.DataFrame(
        [[data[feature] for feature in FEATURES]],
        columns=FEATURES
    )

    # XGBoost prediction
    prediction = fault_model.predict(sample)[0]

    fault_type = fault_encoder.inverse_transform(
        [prediction]
    )[0]

    probabilities = fault_model.predict_proba(sample)[0]

    confidence = float(max(probabilities) * 100)

    # Isolation Forest prediction
    scaled = anomaly_scaler.transform(sample)

    anomaly_prediction = anomaly_model.predict(
        scaled
    )[0]

    anomaly_score = float(
        anomaly_model.decision_function(scaled)[0]
    )

    anomaly_status = (
        "ANOMALY"
        if anomaly_prediction == -1
        else "NORMAL"
    )

    # Rule-based validation
    rule_flags = []

    if data["cpu_usage"] >= 80:
        rule_flags.append("High CPU utilization")

    if data["memory_usage"] >= 85:
        rule_flags.append("High memory utilization")

    if data["incoming_rate_mbps"] >= 60:
        rule_flags.append("High incoming traffic")

    if data["outgoing_rate_mbps"] >= 50:
        rule_flags.append("High outgoing traffic")

    if (
        data["incoming_error_delta"] >= 10
        or data["outgoing_error_delta"] >= 10
    ):
        rule_flags.append("Increased interface errors")

    # Root cause information
    root_cause = ROOT_CAUSES[fault_type]

    # Severity assessment
    severity = root_cause["severity"]

    if fault_type == "NORMAL" and rule_flags:
        severity = "REVIEW_REQUIRED"

    if fault_type == "NORMAL" and anomaly_status == "ANOMALY":
        severity = "REVIEW_REQUIRED"

    return {
        "fault_type": fault_type,
        "confidence": round(confidence, 2),
        "anomaly_status": anomaly_status,
        "anomaly_score": round(anomaly_score, 6),
        "severity": severity,
        "root_cause": root_cause["cause"],
        "explanation": root_cause["explanation"],
        "rule_flags": rule_flags,
        "recommended_actions": root_cause["actions"]
    }


# ==========================================
# DISPLAY REPORT
# ==========================================

def display_report(result):

    print("\n" + "=" * 60)
    print(" AUTONOMOUS NETWORK AI - ROOT CAUSE ANALYSIS")
    print("=" * 60)

    print("\nPredicted Fault:", result["fault_type"])
    print("Model Confidence:", result["confidence"], "%")
    print("Anomaly Status:", result["anomaly_status"])
    print("Anomaly Score:", result["anomaly_score"])

    print("\nSeverity:", result["severity"])

    print("\nRoot Cause:")
    print(result["root_cause"])

    print("\nExplanation:")
    print(result["explanation"])

    print("\nAdditional Rule Flags:")

    if result["rule_flags"]:
        for flag in result["rule_flags"]:
            print("-", flag)
    else:
        print("No additional threshold violations.")

    print("\nRecommended Corrective Actions:")

    for index, action in enumerate(
        result["recommended_actions"], 1
    ):
        print(f"{index}. {action}")

    print("\nAction Status: AWAITING ADMINISTRATOR APPROVAL")

    print("=" * 60)


# ==========================================
# TEST
# ==========================================

if __name__ == "__main__":

    test_data = {
        "cpu_usage": 95,
        "memory_usage": 60,
        "incoming_rate_mbps": 5,
        "outgoing_rate_mbps": 4,
        "incoming_error_delta": 0,
        "outgoing_error_delta": 0
    }

    result = analyze_network(test_data)

    display_report(result)

