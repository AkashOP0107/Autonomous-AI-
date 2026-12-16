"""Apply one explicitly approved, interface admin-state remediation request.

The NETCONF edit is deliberately limited to the existing interface
admin-status leaf. The command refuses pending/rejected requests and requires
the operator to confirm the exact device, interface, and desired state.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from urllib.parse import quote, urlsplit

from ncclient import manager

from netconf_auth import netconf_connection_options


RESTCONF_MODULE = "autonomous-network-remediation"
DEVICE_NAMESPACE = "urn:autonomous-network:device"


def _curl_config_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped.replace("\r", "").replace("\n", "") + '"'


def fetch_approved_request(request_id: str) -> dict:
    base_url = os.getenv("RESTCONF_URL", "http://[::1]:10080").rstrip("/")
    username = os.environ["RESTCONF_USERNAME"]
    password = os.environ["RESTCONF_PASSWORD"]
    host = urlsplit(base_url).hostname
    if urlsplit(base_url).scheme != "https" and host not in {"localhost", "::1", "127.0.0.1"}:
        raise RuntimeError("Use HTTPS for RESTCONF authentication outside loopback.")
    url = (
        f"{base_url}/restconf/data/{RESTCONF_MODULE}:remediation/request="
        f"{quote(request_id, safe='')}"
    )
    result = subprocess.run(
        [
            "curl", "--silent", "--show-error", "--fail-with-body", "--max-time",
            os.getenv("RESTCONF_TIMEOUT", "10"),
            *( ["--http2-prior-knowledge"] if urlsplit(base_url).scheme == "http" else ["--http2"] ),
            "--url", url,
            "--header", "Accept: application/yang-data+json",
            "--config", "-",
        ],
        input=f"user = {_curl_config_quote(username + ':' + password)}\n",
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"Could not read remediation request: {result.stderr.strip() or result.stdout.strip()}")
    payload = json.loads(result.stdout)
    return payload.get(f"{RESTCONF_MODULE}:request", payload)


def mark_request_applied(request: dict) -> None:
    """Record successful execution so a later worker run cannot replay it."""
    base_url = os.getenv("RESTCONF_URL", "http://[::1]:10080").rstrip("/")
    username = os.environ["RESTCONF_USERNAME"]
    password = os.environ["RESTCONF_PASSWORD"]
    url = (
        f"{base_url}/restconf/data/{RESTCONF_MODULE}:remediation/request="
        f"{quote(request['request-id'], safe='')}/execution-state"
    )
    result = subprocess.run(
        [
            "curl", "--silent", "--show-error", "--fail-with-body", "--max-time",
            os.getenv("RESTCONF_TIMEOUT", "10"),
            *( ["--http2-prior-knowledge"] if urlsplit(base_url).scheme == "http" else ["--http2"] ),
            "--request", "PUT", "--url", url,
            "--header", "Content-Type: application/yang-data+json",
            "--header", "Accept: application/yang-data+json",
            "--data-binary", json.dumps(
                {f"{RESTCONF_MODULE}:execution-state": "applied"}
            ),
            "--config", "-",
        ],
        input=f"user = {_curl_config_quote(username + ':' + password)}\n",
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            f"Applied the NETCONF change, but could not record completion: "
            f"{result.stderr.strip() or result.stdout.strip()}"
        )


def apply_request(request: dict, *, confirm: bool = False) -> None:
    if request.get("approval-status") != "approved":
        raise RuntimeError("Remediation request is not administrator-approved.")
    if request.get("execution-state", "not-applied") == "applied":
        raise RuntimeError("Remediation request has already been applied.")
    device = request["device-name"]
    interface = request["interface-name"]
    desired = request["desired-admin-status"]
    if desired not in {"up", "down"}:
        raise RuntimeError("Unsupported remediation. Only admin-status up/down is allowed.")

    message = (
        f"Apply approved remediation to device={device}, interface={interface}, "
        f"admin-status={desired}? Type APPLY to continue: "
    )
    if not confirm and input(message).strip() != "APPLY":
        raise RuntimeError("Operator did not confirm; no change was applied.")

    with manager.connect(
        **netconf_connection_options(),
    ) as connection:
        filter_root = ET.Element(f"{{{DEVICE_NAMESPACE}}}router")
        ET.SubElement(filter_root, f"{{{DEVICE_NAMESPACE}}}hostname")
        filter_interface = ET.SubElement(
            filter_root, f"{{{DEVICE_NAMESPACE}}}interface"
        )
        ET.SubElement(filter_interface, f"{{{DEVICE_NAMESPACE}}}name").text = interface
        ET.SubElement(filter_interface, f"{{{DEVICE_NAMESPACE}}}admin-status")
        reply = connection.get_config(
            source="running",
            filter=("subtree", ET.tostring(filter_root, encoding="unicode")),
        )
        state = ET.fromstring(reply.xml)
        hostname_tag = f"{{{DEVICE_NAMESPACE}}}hostname"
        configured_hostname = next(
            (node.text.strip() for node in state.iter(hostname_tag) if node.text),
            None,
        )
        if configured_hostname != device:
            raise RuntimeError(
                f"Approved device {device!r} does not match connected NETCONF device "
                f"{configured_hostname!r}."
            )
        interface_tag = f"{{{DEVICE_NAMESPACE}}}interface"
        name_tag = f"{{{DEVICE_NAMESPACE}}}name"
        if not any(
            (name_node.text or "").strip() == interface
            for interface_node in state.iter(interface_tag)
            for name_node in interface_node.findall(name_tag)
        ):
            raise RuntimeError(
                f"Interface {interface!r} does not exist on device {device!r}."
            )

        config = ET.Element(f"{{{DEVICE_NAMESPACE}}}router")
        interfaces = ET.SubElement(config, f"{{{DEVICE_NAMESPACE}}}interface")
        ET.SubElement(interfaces, f"{{{DEVICE_NAMESPACE}}}name").text = interface
        ET.SubElement(interfaces, f"{{{DEVICE_NAMESPACE}}}admin-status").text = desired
        connection.edit_config(target="running", config=ET.tostring(config, encoding="unicode"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request_id", help="Administrator-approved request identifier")
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Skip the terminal confirmation (for controlled automation after approval)",
    )
    parser.add_argument(
        "--wait-for-approval",
        action="store_true",
        help="Wait for this request to be approved, then apply it automatically",
    )
    parser.add_argument("--interval", type=float, default=10.0, help="Approval polling interval in seconds")
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error("--interval must be greater than zero")
    try:
        while True:
            request = fetch_approved_request(args.request_id)
            status = request.get("approval-status")
            if request.get("execution-state", "not-applied") == "applied":
                print(f"Request {args.request_id} was already applied; no change made.")
                return
            if status == "rejected":
                raise RuntimeError("Administrator rejected this remediation request.")
            if status == "pending":
                if not args.wait_for_approval:
                    raise RuntimeError("Remediation request is pending administrator approval.")
                print(f"Request {args.request_id} is pending approval.")
                time.sleep(args.interval)
                continue
            print(
                "Loaded remediation: "
                f"device={request['device-name']} interface={request['interface-name']} "
                f"admin-status={request['desired-admin-status']} approval={status}"
            )
            apply_request(request, confirm=args.yes or args.wait_for_approval)
            mark_request_applied(request)
            print(f"Applied approved remediation request {args.request_id}.")
            return
    except Exception as error:
        print(f"Remediation failed: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
