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
        print("Connected to NETCONF device.")

        print("\nSERVER CAPABILITIES:")
        for capability in connection.server_capabilities:
            print(capability)

        print("\nDEVICE OPERATIONAL DATA:")
        response = connection.get()
        print(response.xml)

except Exception as error:
    print("\nNETCONF CONNECTION FAILED")
    print(type(error).__name__, error)
