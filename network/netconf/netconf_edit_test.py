from pathlib import Path
import sys

from ncclient import manager

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai-engine" / "integration"))
from netconf_auth import netconf_connection_options

HOST = "127.0.0.1"
PORT = 830
USERNAME = "adith"

configuration = """
<config xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">
    <router xmlns="urn:autonomous-network:device">
        <interface>
            <name>eth1</name>
            <admin-status>up</admin-status>
        </interface>
    </router>
</config>
"""

try:
    with manager.connect(
        **netconf_connection_options(),
    ) as connection:

        print("\nNETCONF CONNECTION SUCCESSFUL")

        result = connection.edit_config(
            target="running",
            config=configuration,
            default_operation="merge"
        )

        print("\nCONFIGURATION UPDATE SUCCESSFUL")
        print(result.xml)

        updated = connection.get_config(
            source="running",
            filter=("subtree", """
                <router xmlns="urn:autonomous-network:device"/>
            """)
        )

        print("\nUPDATED ROUTER CONFIGURATION:")
        print(updated.xml)

except Exception as error:
    print("\nCONFIGURATION UPDATE FAILED")
    print(type(error).__name__, error)
