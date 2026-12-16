import asyncio
import json
from datetime import datetime, timezone

from pysnmp.hlapi.v3arch.asyncio import (
    SnmpEngine,
    CommunityData,
    UdpTransportTarget,
    ContextData,
    ObjectType,
    ObjectIdentity,
    get_cmd,
    walk_cmd
)

DEVICE_NAME = "Router-01"
DEVICE_IP = "127.0.0.1"
SNMP_PORT = 1161
COMMUNITY = "public"

BASE_OIDS = {
    "cpu_user": "1.3.6.1.4.1.2021.11.9.0",
    "cpu_system": "1.3.6.1.4.1.2021.11.10.0",
    "cpu_idle": "1.3.6.1.4.1.2021.11.11.0",
    "memory_total_kb": "1.3.6.1.4.1.2021.4.5.0",
    "memory_available_kb": "1.3.6.1.4.1.2021.4.6.0",
    "interface_count": "1.3.6.1.2.1.2.1.0"
}

INTERFACE_OIDS = {
    "name": "1.3.6.1.2.1.2.2.1.2",
    "in_bytes": "1.3.6.1.2.1.2.2.1.10",
    "out_bytes": "1.3.6.1.2.1.2.2.1.16",
    "in_errors": "1.3.6.1.2.1.2.2.1.14",
    "out_errors": "1.3.6.1.2.1.2.2.1.20",
    "oper_status": "1.3.6.1.2.1.2.2.1.8"
}


async def get_metric(snmp_engine, target, oid):

    error, status, index, bindings = await get_cmd(
        snmp_engine,
        CommunityData(COMMUNITY, mpModel=1),
        target,
        ContextData(),
        ObjectType(ObjectIdentity(oid))
    )

    if error or status:
        return None

    if bindings:
        return int(bindings[0][1])

    return None


async def walk_metric(snmp_engine, target, oid):

    values = {}

    async for error, status, index, bindings in walk_cmd(
        snmp_engine,
        CommunityData(COMMUNITY, mpModel=1),
        target,
        ContextData(),
        ObjectType(ObjectIdentity(oid)),
        lexicographicMode=False
    ):

        if error or status:
            break

        for name, value in bindings:
            interface_index = int(str(name).split(".")[-1])
            values[interface_index] = value.prettyPrint()

    return values


async def collect_metrics():

    snmp_engine = SnmpEngine()

    target = await UdpTransportTarget.create(
        (DEVICE_IP, SNMP_PORT),
        timeout=3,
        retries=1
    )

    result = {
        "device_name": DEVICE_NAME,
        "device_ip": DEVICE_IP,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu": {},
        "memory": {},
        "interfaces": {}
    }

    try:

        # CPU and system metrics
        for name, oid in BASE_OIDS.items():

            value = await get_metric(
                snmp_engine,
                target,
                oid
            )

            if value is not None:
                result["cpu" if name.startswith("cpu") else "memory"][name] = value

        # Calculate CPU utilization from CPU counters.
        cpu = result["cpu"]

        if all(k in cpu for k in ("cpu_user", "cpu_system", "cpu_idle")):

            total = cpu["cpu_user"] + cpu["cpu_system"] + cpu["cpu_idle"]

            if total > 0:
                result["cpu"]["utilization_percent"] = round(
                    100 * (cpu["cpu_user"] + cpu["cpu_system"]) / total,
                    2
                )

        # Calculate memory utilization.
        memory = result["memory"]

        if all(k in memory for k in ("memory_total_kb", "memory_available_kb")):

            total = memory["memory_total_kb"]
            available = memory["memory_available_kb"]

            if total > 0:
                result["memory"]["utilization_percent"] = round(
                    100 * (total - available) / total,
                    2
                )

        # Collect interface metrics.
        for metric, oid in INTERFACE_OIDS.items():

            result_data = await walk_metric(
                snmp_engine,
                target,
                oid
            )

            for index, value in result_data.items():

                interface = result["interfaces"].setdefault(
                    str(index),
                    {}
                )

                interface[metric] = value

        return result

    finally:
        snmp_engine.close_dispatcher()


async def main():

    print("ADVANCED SNMP MONITORING STARTED")

    while True:

        try:

            data = await collect_metrics()

            print(json.dumps(data, indent=4))

        except Exception as error:

            print("Monitoring error:", error)

        print("=" * 65)

        await asyncio.sleep(10)


if __name__ == "__main__":

    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        print("SNMP monitoring stopped.")