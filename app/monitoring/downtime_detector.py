from datetime import datetime
from pathlib import Path

from app.config import settings
from app.database.incident_repository import IncidentRepository
from app.monitoring.winbox_screenshot import capture_winbox_screenshot
from app.telegram.notifier import TelegramNotifier


class DowntimeDetector:

    def __init__(
        self,
        threshold: int = 3,
        repository: IncidentRepository | None = None,
        router_name: str = "Sample MikroTik Router",
        router_ip: str = "192.168.88.1",
        notifier: TelegramNotifier | None = None,
        capture_screenshot: bool = settings.CAPTURE_SCREENSHOT_ON_DOWNTIME,
    ):
        self.threshold = threshold
        self.repository = repository
        self.router_name = router_name
        self.router_ip = router_ip
        self.notifier = notifier
        self.capture_screenshot = capture_screenshot

        self.failure_count = 0
        self.is_down = False
        self.downtime_start = None
        self.detection_time = None
        self.incident_id = None

    def _capture_evidence_screenshot(self) -> Path | None:
        if not self.capture_screenshot:
            return None
        try:
            screenshot_path = capture_winbox_screenshot()
            print(f"[SCREENSHOT] Captured: {screenshot_path}")
            return screenshot_path
        except Exception as error:
            print(f"[SCREENSHOT ERROR] {error}")
            return None

    def process_event(self, event: dict):
        message = event["message"].lower()
        timestamp = event["timestamp"]

        # ==========================================
        # CONNECTION FAILURE
        # ==========================================
        if message in ("gateway unreachable", "server timeout"):
            self.failure_count += 1

            if self.failure_count == 1:
                self.downtime_start = timestamp

            print(
                f"[MONITOR] Failed checks: "
                f"{self.failure_count}/{self.threshold}"
            )

            if self.failure_count >= self.threshold and not self.is_down:
                self.is_down = True
                self.detection_time = timestamp

                print("\n" + "!" * 50)
                print("DOWNTIME CONFIRMED")
                print(f"Router/Context: {self.router_name}")
                print(f"Monitored Target IP: {self.router_ip}")
                print(f"Outage Started: {self.downtime_start}")
                print(f"Detected At: {self.detection_time}")

                if self.repository:
                    incident = self.repository.create_incident(
                        router_name=self.router_name,
                        router_ip=self.router_ip,
                        outage_start=datetime.strptime(
                            self.downtime_start,
                            "%Y-%m-%d %H:%M:%S",
                        ),
                        detection_time=datetime.strptime(
                            self.detection_time,
                            "%Y-%m-%d %H:%M:%S",
                        ),
                    )
                    self.incident_id = incident.id
                    print(f"Incident saved to database. ID: {incident.id}")

                print("!" * 50 + "\n")

                screenshot_path = self._capture_evidence_screenshot()

                if self.notifier:
                    notification = (
                        "🚨 DOWNTIME ALERT\n\n"
                        f"Source: {self.router_name}\n"
                        f"Monitored IP: {self.router_ip}\n"
                        f"Outage Started: {self.downtime_start}\n"
                        f"Detected At: {self.detection_time}\n"
                        f"Failed Checks: {self.failure_count}\n"
                        "Status: DOWN"
                    )

                    if screenshot_path and screenshot_path.exists():
                        self.notifier.send_photo_sync(
                            photo_path=screenshot_path,
                            caption=notification,
                        )
                    else:
                        self.notifier.send_message_sync(notification)

        # ==========================================
        # CONNECTION RECOVERY
        # ==========================================
        elif message in ("gateway reachable", "server reachable"):
            self.failure_count = 0

            if self.notifier:
                flushed = self.notifier.flush_pending()
                if flushed > 0:
                    print(f"[TELEGRAM QUEUE] Flushed {flushed} queued item(s).")

            if self.is_down:
                recovery_time = timestamp

                start = datetime.strptime(
                    self.downtime_start,
                    "%Y-%m-%d %H:%M:%S",
                )
                end = datetime.strptime(
                    recovery_time,
                    "%Y-%m-%d %H:%M:%S",
                )

                duration = end - start
                downtime_seconds = int(duration.total_seconds())

                print("\n" + "=" * 50)
                print("CONNECTION RECOVERED")
                print(f"Source: {self.router_name}")
                print(f"Monitored IP: {self.router_ip}")
                print(f"Outage Started: {self.downtime_start}")
                print(f"Detected At: {self.detection_time}")
                print(f"Recovered At: {recovery_time}")
                print(f"Actual Downtime: {duration}")

                if self.repository and self.incident_id:
                    incident = self.repository.resolve_incident(
                        incident_id=self.incident_id,
                        recovery_time=end,
                        downtime_seconds=downtime_seconds,
                    )
                    if incident:
                        print(
                            f"Incident #{incident.id} "
                            f"updated: {incident.status}"
                        )

                print("=" * 50 + "\n")

                if self.notifier:
                    notification = (
                        "✅ RECOVERY ALERT\n\n"
                        f"Source: {self.router_name}\n"
                        f"Monitored IP: {self.router_ip}\n"
                        f"Outage Started: {self.downtime_start}\n"
                        f"Detected At: {self.detection_time}\n"
                        f"Recovered At: {recovery_time}\n"
                        f"Total Downtime: {duration}\n"
                        "Status: ONLINE"
                    )
                    self.notifier.send_message_sync(notification)

                self.is_down = False
                self.downtime_start = None
                self.detection_time = None
                self.incident_id = None