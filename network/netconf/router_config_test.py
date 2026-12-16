from pathlib import Path
import sys

from ncclient import manager

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai-engine" / "integration"))
from netconf_auth import netconf_connection_options

try:
    with manager.connect(
        **netconf_connection_options(),
    ) as connection:

        print("\nNETCONF CONNECTION SUCCESSFUL")

        result = connection.get_config(
            source="running",
            filter=("subtree", """
                <router xmlns="urn:autonomous-network:device"/>
            """)
        )

        print("\nROUTER-01 CONFIGURATION:")
        print(result.xml)

except Exception as error:
    print("\nERROR:", type(error).__name__, error)
