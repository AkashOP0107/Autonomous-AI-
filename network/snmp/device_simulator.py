import random
import time
import json
from datetime import datetime


class NetworkDeviceSimulator:

    def __init__(self, device_name, ip_address):
        self.device_name = device_name
        self.ip_address = ip_address

    def generate_metrics(self):

        cpu_usage = round(random.uniform(20, 95), 2)
        memory_usage = round(random.uniform(30, 90), 2)

        incoming_traffic = random.randint(1000, 10000)
        outgoing_traffic = random.randint(1000, 10000)

        packet_loss = round(random.uniform(0, 5), 2)
        latency = round(random.uniform(5, 200), 2)

        status = "ONLINE"

        if cpu_usage > 90 or packet_loss > 4:
            status = "WARNING"

        return {
            "device_name": self.device_name,
            "ip_address": self.ip_address,
            "timestamp": datetime.now().isoformat(),
            "cpu_usage": cpu_usage,
            "memory_usage": memory_usage,
            "incoming_traffic": incoming_traffic,
            "outgoing_traffic": outgoing_traffic,
            "packet_loss": packet_loss,
            "latency": latency,
            "status": status
        }


if __name__ == "__main__":

    router = NetworkDeviceSimulator(
        device_name="Router-01",
        ip_address="192.168.1.1"
    )

    while True:

        metrics = router.generate_metrics()

        print(json.dumps(metrics, indent=4))

        print("-" * 50)

        time.sleep(5)