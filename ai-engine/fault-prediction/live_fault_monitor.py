import os
import time
import joblib
import psycopg2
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


def get_connection():
    return psycopg2.connect(
        host="localhost",
        database="network_management",
        user="networkadmin",
        password=os.environ["DB_PASSWORD"]
    )


def get_latest_telemetry():
    query = """
        SELECT cpu_usage, memory_usage,
               incoming_bytes, outgoing_bytes,
               incoming_errors, outgoing_errors,
               device_name, collected_at
        FROM network_telemetry
        ORDER BY collected_at DESC
        LIMIT 1;
    """

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(query)
            return cursor.fetchone()


def main():
    model = joblib.load(MODEL_PATH)
    encoder = joblib.load(ENCODER_PATH)

    print("=" * 60)
    print("       LIVE AUTONOMOUS NETWORK FAULT MONITOR")
    print("=" * 60)

    while True:
        try:
            record = get_latest_telemetry()

            if not record:
                print("No telemetry records available.")
                time.sleep(10)
                continue

            values = record[:6]
            device_name = record[6]
            collected_at = record[7]

            input_data = pd.DataFrame(
                [values],
                columns=FEATURES
            )

            prediction = model.predict(input_data)[0]
            probabilities = model.predict_proba(input_data)[0]

            fault = encoder.inverse_transform([prediction])[0]
            confidence = max(probabilities) * 100

            print("\nDevice:", device_name)
            print("Collected:", collected_at)
            print("CPU:", values[0], "%")
            print("Memory:", values[1], "%")
            print("Incoming errors:", values[4])
            print("Outgoing errors:", values[5])

            print("\nPredicted condition:", fault)
            print(f"Confidence: {confidence:.2f}%")

            if fault == "NORMAL":
                print("Status: NORMAL")
            else:
                print("Status: FAULT DETECTED")

            print("-" * 60)

        except Exception as error:
            print("Monitoring error:", error)

        time.sleep(10)


if __name__ == "__main__":
    main()
