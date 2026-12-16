"""PostgreSQL persistence and consecutive anomaly tracking for V4."""

import json
import os
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor


def load_database_environment():
    """Load the private local database environment file if present."""
    env_file = (
        Path.home()
        / ".config"
        / "autonomous-network-ai"
        / "db.env"
    )

    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()

            if not line or line.startswith("#") or "=" not in line:
                continue

            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def get_connection():
    load_database_environment()

    password = os.getenv("DB_PASSWORD")
    if not password:
        raise RuntimeError("DB_PASSWORD is missing.")

    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "network_management"),
        user=os.getenv("DB_USER", "ai_monitor"),
        password=password,
        connect_timeout=5,
    )


def record_analysis(sample: dict, result: dict) -> dict:
    """Store one V4 result and calculate its consecutive anomaly state."""

    device = sample["device_name"]
    collected_at = sample["collected_at"]
    features = sample["features"]

    anomaly = result["anomaly_status"].upper() == "ANOMALY"

    connection = get_connection()

    try:
        with connection:
            with connection.cursor() as cursor:

                # Serialize writes for the same device.
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))",
                    (device,),
                )

                # Do not count duplicate samples twice.
                cursor.execute(
                    """
                    SELECT anomaly_streak, persistence_state
                    FROM ai_analysis_history
                    WHERE device_name = %s AND collected_at = %s
                    """,
                    (device, collected_at),
                )

                existing = cursor.fetchone()

                if existing:
                    return {
                        "anomaly_streak": existing[0],
                        "persistence_state": existing[1],
                        "duplicate": True,
                    }

                # Only consecutive samples within 30 seconds count.
                cursor.execute(
                    """
                    SELECT anomaly_streak, collected_at
                    FROM ai_analysis_history
                    WHERE device_name = %s
                    ORDER BY collected_at DESC
                    LIMIT 1
                    """,
                    (device,),
                )

                previous = cursor.fetchone()

                streak = 0

                if anomaly:
                    if previous:
                        cursor.execute(
                            "SELECT (%s::timestamptz - %s::timestamptz)",
                            (collected_at, previous[1]),
                        )
                        elapsed = cursor.fetchone()[0].total_seconds()

                        if 0 < elapsed <= 30 and previous[0] > 0:
                            streak = previous[0] + 1
                        else:
                            streak = 1
                    else:
                        streak = 1

                if streak == 0:
                    persistence_state = "OBSERVATION"
                elif streak == 1:
                    persistence_state = "OBSERVATION"
                elif streak <= 3:
                    persistence_state = "WATCH"
                else:
                    persistence_state = "PERSISTENT_ANOMALY"

                approval_status = (
                    "not-required"
                    if result["fault_type"] == "NORMAL"
                    and result["severity"] == "LOW"
                    else "awaiting-administrator-approval"
                )

                cursor.execute(
                    """
                    INSERT INTO ai_analysis_history (
                        device_name,
                        collected_at,
                        fault_type,
                        predicted_fault_type,
                        confidence,
                        anomaly_status,
                        anomaly_score,
                        severity,
                        root_cause,
                        explanation,
                        approval_status,
                        anomaly_streak,
                        persistence_state,
                        sample_features
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s::jsonb
                    )
                    ON CONFLICT (device_name, collected_at)
                    DO NOTHING
                    """,
                    (
                        device,
                        collected_at,
                        result["fault_type"],
                        result.get("predicted_fault_type"),
                        result["confidence"],
                        result["anomaly_status"].upper(),
                        result["anomaly_score"],
                        result["severity"],
                        result["root_cause"],
                        result["explanation"],
                        approval_status,
                        streak,
                        persistence_state,
                        json.dumps(features),
                    ),
                )

        return {
            "anomaly_streak": streak,
            "persistence_state": persistence_state,
            "duplicate": False,
        }

    finally:
        connection.close()


def get_analysis_history(
    device_name: str,
    limit: int = 100,
    before: str | None = None,
) -> list[dict]:
    """Return persisted analyses newest first for a device.

    ``before`` is an optional ISO-8601 timestamp cursor. The query is
    read-only, bounded, and returns decoded JSONB sample features.
    """
    if not device_name or not device_name.strip():
        raise ValueError("device_name must not be empty")
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 1000:
        raise ValueError("limit must be an integer between 1 and 1000")

    connection = get_connection()
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(
                """
                SELECT device_name, collected_at, fault_type,
                       predicted_fault_type, confidence, anomaly_status,
                       anomaly_score, severity, root_cause, explanation,
                       approval_status, anomaly_streak, persistence_state,
                       sample_features
                FROM ai_analysis_history
                WHERE device_name = %s
                  AND (%s IS NULL OR collected_at < %s::timestamptz)
                ORDER BY collected_at DESC
                LIMIT %s
                """,
                (device_name, before, before, limit),
            )
            return [dict(row) for row in cursor.fetchall()]
    finally:
        connection.close()
