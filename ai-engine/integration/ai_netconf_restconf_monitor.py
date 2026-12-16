"""Analyze the latest device telemetry and publish findings through RESTCONF.

NETCONF is used to confirm the target device and obtain its configured hostname.
RESTCONF updates only the autonomous-network-ai analysis resource. It never
edits the router's configuration.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

import psycopg2
from ncclient import manager


PROJECT_ROOT = Path(__file__).resolve().parents[2]
ROOT_CAUSE_DIR = PROJECT_ROOT / "ai-engine" / "root-cause-analysis"
sys.path.insert(0, str(ROOT_CAUSE_DIR))
from v4_decision_fusion import analyze_network_v4  # noqa: E402
from v4_persistence import load_database_environment, record_analysis  # noqa: E402
from netconf_auth import netconf_connection_options  # noqa: E402


ROUTER_NAMESPACE = "urn:autonomous-network:device"
AI_MODULE = "autonomous-network-ai"


def required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Required environment variable {name} is missing.")
    return value


def get_netconf_hostname() -> str:
    """Fetch the configured router hostname using NETCONF."""
    filter_xml = (
        f'<router xmlns="{ROUTER_NAMESPACE}"><hostname/></router>'
    )
    with manager.connect(
        **netconf_connection_options(),
    ) as connection:
        reply = connection.get_config(
            source="running",
            filter=("subtree", filter_xml),
        )

    root = ElementTree.fromstring(reply.xml)
    hostname_tag = f"{{{ROUTER_NAMESPACE}}}hostname"
    for node in root.iter(hostname_tag):
        if node.text and node.text.strip():
            return node.text.strip()
    raise RuntimeError("NETCONF reply did not contain the router hostname.")


def get_latest_telemetry(device_name: str) -> dict | None:
    """Read model features and calculate interface error deltas in SQL."""
    load_database_environment()
    password = required_env("DB_PASSWORD")
    query = """
        WITH ordered_samples AS (
            SELECT
                device_name,
                collected_at,
                cpu_usage,
                memory_usage,
                incoming_rate_mbps,
                outgoing_rate_mbps,
                incoming_errors,
                outgoing_errors,
                LAG(incoming_errors, 1, incoming_errors) OVER (
                    PARTITION BY device_name ORDER BY collected_at
                ) AS previous_incoming_errors,
                LAG(outgoing_errors, 1, outgoing_errors) OVER (
                    PARTITION BY device_name ORDER BY collected_at
                ) AS previous_outgoing_errors
            FROM network_telemetry
            WHERE device_name = %s
        )
        SELECT
            cpu_usage,
            memory_usage,
            incoming_rate_mbps,
            outgoing_rate_mbps,
            GREATEST(incoming_errors - previous_incoming_errors, 0),
            GREATEST(outgoing_errors - previous_outgoing_errors, 0),
            collected_at
        FROM ordered_samples
        ORDER BY collected_at DESC
        LIMIT 1;
    """

    with psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "network_management"),
        user=os.getenv("DB_USER", "networkadmin"),
        password=password,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (device_name,))
            row = cursor.fetchone()

    if row is None:
        return None

    feature_names = (
        "cpu_usage",
        "memory_usage",
        "incoming_rate_mbps",
        "outgoing_rate_mbps",
        "incoming_error_delta",
        "outgoing_error_delta",
    )
    if any(value is None for value in row[:6]):
        raise RuntimeError("Latest telemetry sample contains a missing model feature.")
    features = {
        name: float(value)
        for name, value in zip(feature_names, row[:6])
    }

    collected_at = row[6]
    if collected_at.tzinfo is None:
        collected_at = collected_at.replace(tzinfo=timezone.utc)
    return {
        "device_name": device_name,
        "collected_at": collected_at.astimezone(timezone.utc).isoformat(),
        "features": features,
    }


def make_report(sample: dict, result: dict) -> dict:
    """Build the JSON body for the autonomous-network-ai YANG list entry."""
    approval_status = (
        "not-required"
        if result["fault_type"] == "NORMAL" and result["severity"] == "LOW"
        else "awaiting-administrator-approval"
    )
    return {
        "autonomous-network-ai:analysis-report": {
            "device-name": sample["device_name"],
            "collected-at": sample["collected_at"],
            "fault-type": result["fault_type"],
            "confidence": f"{float(result['confidence']):.2f}",
            "anomaly-status": result["anomaly_status"].lower(),
            "anomaly-score": f"{float(result['anomaly_score']):.6f}",
            "severity": result["severity"],
            "root-cause": result["root_cause"],
            "explanation": result["explanation"],
            "rule-flag": result["rule_flags"],
            "recommended-action": result["recommended_actions"],
            "approval-status": approval_status,
        }
    }


def _curl_config_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    escaped = escaped.replace("\r", "").replace("\n", "")
    return f'"{escaped}"'


def publish_report(report: dict) -> None:
    """PUT the report using curl's HTTP/2 support without shell expansion."""
    base_url = os.getenv("RESTCONF_URL", "http://[::1]:10080").rstrip("/")
    username = required_env("RESTCONF_USERNAME")
    password = required_env("RESTCONF_PASSWORD")
    url = f"{base_url}/restconf/data/{AI_MODULE}:analysis-report"

    scheme = urlsplit(base_url).scheme
    if scheme not in {"http", "https"}:
        raise RuntimeError("RESTCONF_URL must use http or https.")
    hostname = urlsplit(base_url).hostname
    is_loopback = hostname == "localhost"
    if hostname:
        try:
            is_loopback = is_loopback or ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            pass
    if (
        scheme == "http"
        and not is_loopback
        and os.getenv("RESTCONF_ALLOW_INSECURE_HTTP", "false").lower()
        not in {"1", "true", "yes"}
    ):
        raise RuntimeError(
            "RESTCONF basic authentication requires HTTPS for non-loopback hosts. "
            "Set RESTCONF_ALLOW_INSECURE_HTTP=true only on a trusted lab network."
        )
    http2_args = ["--http2-prior-knowledge"] if scheme == "http" else ["--http2"]
    command = [
        "curl",
        "--silent",
        "--show-error",
        "--max-time",
        os.getenv("RESTCONF_TIMEOUT", "10"),
        *http2_args,
        "--request",
        "PUT",
        "--url",
        url,
        "--header",
        "Content-Type: application/yang-data+json",
        "--header",
        "Accept: application/yang-data+json",
        "--data-binary",
        json.dumps(report, separators=(",", ":")),
        "--write-out",
        "\\n%{http_code}",
        "--config",
        "-",
    ]
    curl_config = (
        f"user = {_curl_config_quote(username + ':' + password)}\n"
    )
    response = subprocess.run(
        command,
        input=curl_config,
        capture_output=True,
        text=True,
        check=False,
    )
    if response.returncode != 0:
        raise RuntimeError(f"RESTCONF request failed: {response.stderr.strip()}")

    body, separator, status_text = response.stdout.rpartition("\n")
    if not separator or not status_text.isdigit():
        raise RuntimeError("RESTCONF response did not include an HTTP status code.")
    status = int(status_text)
    if not 200 <= status < 300:
        raise RuntimeError(f"RESTCONF returned HTTP {status}: {body.strip()}")


def process_once() -> bool:
    device_name = get_netconf_hostname()
    sample = get_latest_telemetry(device_name)
    if sample is None:
        print(f"No PostgreSQL telemetry exists for NETCONF device {device_name}.")
        return False

    result = analyze_network_v4(sample["features"])
    persistence = record_analysis(sample, result)
    report = make_report(sample, result)
    publish_report(report)

    print(
        f"Published {result['fault_type']} analysis for {device_name} "
        f"({result['confidence']:.2f}% confidence, "
        f"{report['autonomous-network-ai:analysis-report']['approval-status']}; "
        f"anomaly streak={persistence['anomaly_streak']}, "
        f"persistence={persistence['persistence_state']})."
    )
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Process one telemetry sample and exit.")
    parser.add_argument("--interval", type=float, default=10.0, help="Polling interval in seconds.")
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error("--interval must be greater than zero")

    if args.once:
        process_once()
        return

    last_sample: tuple[str, str] | None = None
    while True:
        try:
            device_name = get_netconf_hostname()
            sample = get_latest_telemetry(device_name)
            if sample is None:
                print(f"No PostgreSQL telemetry exists for NETCONF device {device_name}.")
            else:
                sample_key = (device_name, sample["collected_at"])
                if sample_key != last_sample:
                    result = analyze_network_v4(sample["features"])
                    persistence = record_analysis(sample, result)
                    publish_report(make_report(sample, result))
                    print(
                        f"Published {result['fault_type']} analysis for {device_name} "
                        f"({result['confidence']:.2f}% confidence; "
                        f"anomaly streak={persistence['anomaly_streak']}, "
                        f"persistence={persistence['persistence_state']})."
                    )
                    last_sample = sample_key
        except Exception as error:
            print(f"AI network integration error: {type(error).__name__}: {error}", file=sys.stderr)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
