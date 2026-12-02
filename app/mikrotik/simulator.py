
import time
from datetime import datetime


class MikroTikSimulator:

    def __init__(self, router_name: str):
        self.router_name = router_name

    def generate_logs(self):

        sample_events = [
            "ether1 link up",
            "ether1 link down",
            "gateway unreachable",
            "gateway unreachable",
            "gateway unreachable",
            "ether1 link up",
            "gateway reachable",
        ]

        print(f"\nConnecting to simulated router: {self.router_name}")
        print("=" * 60)

        for event in sample_events:

            timestamp = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            log_entry = {
                "timestamp": timestamp,
                "router": self.router_name,
                "message": event,
            }

            print(
                f"[{log_entry['timestamp']}] "
                f"{log_entry['router']} | "
                f"{log_entry['message']}"
            )

            time.sleep(2)

        print("=" * 60)
        print("Simulation completed.")
