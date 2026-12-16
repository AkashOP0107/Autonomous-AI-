import asyncio
import json
import os
import time
from datetime import datetime, timezone

import psycopg2

from pysnmp.hlapi.v3arch.asyncio import (
    SnmpEngine,
    CommunityData,
    UdpTransportTarget,
    ContextData,
    ObjectType,
    ObjectIdentity,
    get_cmd,
)


# ==========================================
# SNMP CONFIGURATION
# ==========================================

DEVICE_NAME = "Router-01"
DEVICE_IP = "127.0.0.1"
SNMP_PORT = 1161
COMMUNITY = "public"

INTERFACE_INDEX = 2
COLLECTION_INTERVAL = 10

previous_counters = None


# ==========================================
# SNMP OIDS
# ==========================================

OIDS = {
    "cpu_idle": "1.3.6.1.4.1.2021.11.11.0",

    "memory_total": "1.3.6.1.4.1.2021.4.5.0",
    "memory_available": "1.3.6.1.4.1.2021.4.6.0",

    "incoming_bytes":
        f"1.3.6.1.2.1.2.2.1.10.{INTERFACE_INDEX}",

    "outgoing_bytes":
        f"1.3.6.1.2.1.2.2.1.16.{INTERFACE_INDEX}",

    "incoming_errors":
        f"1.3.6.1.2.1.2.2.1.14.{INTERFACE_INDEX}",

    "outgoing_errors":
        f"1.3.6.1.2.1.2.2.1.20.{INTERFACE_INDEX}",
}


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_database_connection():
    """Connect using the protected AI database environment."""

    from pathlib import Path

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

    password = os.getenv("DB_PASSWORD")

    if not password:
        raise RuntimeError("DB_PASSWORD environment variable is missing.")

    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "network_management"),
        user=os.getenv("DB_USER", "ai_monitor"),
        password=password,
        connect_timeout=5,
    )


# ==========================================
# SNMP METRIC COLLECTION
# ==========================================

async def collect_snmp_metrics():

    engine = SnmpEngine()

    try:

        target = await UdpTransportTarget.create(
            (DEVICE_IP, SNMP_PORT),
            timeout=3,
            retries=1,
        )

        request = [
            ObjectType(ObjectIdentity(oid))
            for oid in OIDS.values()
        ]

        (
            error_indication,
            error_status,
            error_index,
            var_binds,
        ) = await get_cmd(
            engine,
            CommunityData(COMMUNITY, mpModel=1),
            target,
            ContextData(),
            *request,
        )

        if error_indication:
            raise RuntimeError(str(error_indication))

        if error_status:
            raise RuntimeError(
                f"{error_status.prettyPrint()} "
                f"at index {error_index}"
            )

        values = {
            name: int(var_bind[1])
            for name, var_bind in zip(OIDS.keys(), var_binds)
        }

        # CPU utilization from idle percentage
        cpu_usage = max(
            0,
            min(100, 100 - values["cpu_idle"])
        )

        # Memory utilization
        total_memory = values["memory_total"]
        available_memory = values["memory_available"]

        memory_usage = (
            ((total_memory - available_memory) / total_memory) * 100
            if total_memory > 0
            else 0
        )

        # Traffic-rate calculation
        global previous_counters

        current_time = time.monotonic()

        incoming_rate_mbps = 0.0
        outgoing_rate_mbps = 0.0

        current_counters = {
            "incoming_bytes": values["incoming_bytes"],
            "outgoing_bytes": values["outgoing_bytes"],
            "time": current_time,
        }

        if previous_counters is not None:

            elapsed = (
                current_time - previous_counters["time"]
            )

            if elapsed > 0:

                incoming_delta = (
                    current_counters["incoming_bytes"]
                    - previous_counters["incoming_bytes"]
                )

                outgoing_delta = (
                    current_counters["outgoing_bytes"]
                    - previous_counters["outgoing_bytes"]
                )

                # Handle 32-bit counter rollover/reset
                if incoming_delta >= 0:
                    incoming_rate_mbps = (
                        incoming_delta * 8 / elapsed / 1_000_000
                    )

                if outgoing_delta >= 0:
                    outgoing_rate_mbps = (
                        outgoing_delta * 8 / elapsed / 1_000_000
                    )

        previous_counters = current_counters

        metrics = {
            "cpu_usage": round(cpu_usage, 2),
            "memory_usage": round(memory_usage, 2),

            "incoming_bytes": values["incoming_bytes"],
            "outgoing_bytes": values["outgoing_bytes"],

            "incoming_rate_mbps": round(
                incoming_rate_mbps, 4
            ),

            "outgoing_rate_mbps": round(
                outgoing_rate_mbps, 4
            ),

            "incoming_errors": values["incoming_errors"],
            "outgoing_errors": values["outgoing_errors"],
        }

        return metrics

    finally:
        engine.close_dispatcher()


# ==========================================
# SAVE TELEMETRY TO POSTGRESQL
# ==========================================

def save_telemetry(metrics):

    connection = get_database_connection()

    try:
        with connection.cursor() as cursor:

            query = """
                INSERT INTO network_telemetry (
                    device_name,
                    device_ip,
                    cpu_usage,
                    memory_usage,
                    incoming_bytes,
                    outgoing_bytes,
                    incoming_rate_mbps,
                    outgoing_rate_mbps,
                    incoming_errors,
                    outgoing_errors,
                    collected_at
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s
                )
            """

            values = (
                DEVICE_NAME,
                DEVICE_IP,
                metrics["cpu_usage"],
                metrics["memory_usage"],
                metrics["incoming_bytes"],
                metrics["outgoing_bytes"],
                metrics["incoming_rate_mbps"],
                metrics["outgoing_rate_mbps"],
                metrics["incoming_errors"],
                metrics["outgoing_errors"],
                datetime.now(timezone.utc),
            )

            cursor.execute(query, values)

        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

# ==========================================
# MAIN MONITORING LOOP
# ==========================================

async def main():

    print("=" * 60)
    print(" AUTONOMOUS NETWORK AI - SNMP TELEMETRY COLLECTOR")
    print("=" * 60)

    print(f"Device: {DEVICE_NAME}")
    print(f"Interface: eth0 ({INTERFACE_INDEX})")
    print(f"SNMP endpoint: {DEVICE_IP}:{SNMP_PORT}")
    print(f"Collection interval: {COLLECTION_INTERVAL} seconds")

    print("Traffic rates are calculated between consecutive samples.")
    print("Press Ctrl+C to stop.")

    print("=" * 60)

    while True:

        try:

            metrics = await collect_snmp_metrics()

            save_telemetry(metrics)

            timestamp = datetime.now().strftime("%H:%M:%S")

            print(
                f"\n[{timestamp}] Telemetry saved successfully"
            )

            print(json.dumps(metrics, indent=4))

        except Exception as error:

            print("\nCollection error:", error)

        await asyncio.sleep(COLLECTION_INTERVAL)


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("\nTelemetry collector stopped.")
