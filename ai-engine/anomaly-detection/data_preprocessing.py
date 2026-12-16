import os
import pandas as pd
import psycopg2

from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

OUTPUT_PATH = Path(
    "data/processed/network_telemetry_processed.csv"
)

FEATURES = [
    "cpu_usage",
    "memory_usage",
    "incoming_rate_mbps",
    "outgoing_rate_mbps",
    "incoming_error_delta",
    "outgoing_error_delta"
]


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    password = os.getenv("DB_PASSWORD")

    if not password:
        raise RuntimeError(
            "DB_PASSWORD environment variable is missing."
        )

    return psycopg2.connect(
        host="localhost",
        database="network_management",
        user="networkadmin",
        password=password
    )


# ==========================================
# FETCH TELEMETRY
# ==========================================

def fetch_telemetry():

    query = """
        SELECT
            device_name,
            collected_at,
            cpu_usage,
            memory_usage,
            incoming_rate_mbps,
            outgoing_rate_mbps,
            incoming_errors,
            outgoing_errors
        FROM network_telemetry
        ORDER BY device_name, collected_at;
    """

    connection = get_connection()

    try:
        df = pd.read_sql_query(query, connection)
    finally:
        connection.close()

    return df


# ==========================================
# DATA PREPROCESSING
# ==========================================

def preprocess_data(df):

    if df.empty:
        raise ValueError("No telemetry records found.")

    print("\nOriginal dataset:", df.shape)

    # Remove duplicate records
    df = df.drop_duplicates(
        subset=["device_name", "collected_at"]
    )

    # Convert metrics to numeric values
    numeric_columns = [
        "cpu_usage",
        "memory_usage",
        "incoming_rate_mbps",
        "outgoing_rate_mbps",
        "incoming_errors",
        "outgoing_errors"
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column], errors="coerce"
        )

    # Calculate changes in cumulative error counters
    df = df.sort_values(
        ["device_name", "collected_at"]
    )

    df["incoming_error_delta"] = (
        df.groupby("device_name")["incoming_errors"]
        .diff()
        .fillna(0)
        .clip(lower=0)
    )

    df["outgoing_error_delta"] = (
        df.groupby("device_name")["outgoing_errors"]
        .diff()
        .fillna(0)
        .clip(lower=0)
    )

    # Handle missing values
    for column in FEATURES:
        df[column] = df[column].fillna(0)

    # Remove invalid measurements
    df["cpu_usage"] = df["cpu_usage"].clip(0, 100)
    df["memory_usage"] = df["memory_usage"].clip(0, 100)

    df["incoming_rate_mbps"] = (
        df["incoming_rate_mbps"].clip(lower=0)
    )

    df["outgoing_rate_mbps"] = (
        df["outgoing_rate_mbps"].clip(lower=0)
    )

    # Keep relevant columns
    processed_df = df[
        [
            "device_name",
            "collected_at"
        ] + FEATURES
    ].copy()

    processed_df = processed_df.dropna(
        subset=FEATURES
    )

    return processed_df


# ==========================================
# SAVE PROCESSED DATA
# ==========================================

def save_processed_data(df):

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        OUTPUT_PATH,
        index=False
    )

    print("\nProcessed dataset saved:")
    print(OUTPUT_PATH)


# ==========================================
# MAIN
# ==========================================

def main():

    print("=" * 60)
    print(" AUTONOMOUS NETWORK AI - DATA PREPROCESSING")
    print("=" * 60)

    print("\nFetching telemetry from PostgreSQL...")

    df = fetch_telemetry()

    print("Records retrieved:", len(df))

    print("\nPreprocessing telemetry...")

    processed_df = preprocess_data(df)

    save_processed_data(processed_df)

    print("\nProcessed dataset shape:")
    print(processed_df.shape)

    print("\nSelected features:")
    print(FEATURES)

    print("\nMissing values:")
    print(processed_df[FEATURES].isnull().sum())

    print("\nLatest processed records:")
    print(processed_df.tail(5).to_string(index=False))

    print("\nData preprocessing completed successfully!")


if __name__ == "__main__":
    main()

