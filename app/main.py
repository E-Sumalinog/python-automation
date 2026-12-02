import time
from datetime import datetime

from icmplib import ping

from app.config import settings
from app.database.connection import SessionLocal
from app.database.incident_repository import IncidentRepository
from app.monitoring.downtime_detector import DowntimeDetector
from app.telegram.notifier import TelegramNotifier


def check_target_status(target_ip: str, simulate_down: bool, timestamp: str) -> str:
    """
    Current PC/simulation check.
    When live MikroTik integration is added later, this function can be
    replaced or extended to query MikroTik ping/interface status.
    """
    if simulate_down:
        print(f"[SIMULATED DOWN] {timestamp} | Target IP: {target_ip}")
        return "gateway unreachable"

    try:
        result = ping(
            target_ip,
            count=1,
            timeout=2,
            privileged=False,
        )

        if result.is_alive:
            print(
                f"[ONLINE] {timestamp} | "
                f"Target: {target_ip} | "
                f"RTT: {result.avg_rtt:.2f} ms"
            )
            return "gateway reachable"

        print(
            f"[FAILED CHECK] {timestamp} | "
            f"Target: {target_ip} did not respond"
        )
        return "gateway unreachable"

    except Exception as error:
        print(f"[PING ERROR] {timestamp} | {error}")
        return "gateway unreachable"


def main():
    target_ip = settings.SERVER_IP
    source_label = (
        f"{settings.ROUTER_NAME} (Simulated/PC - No Live MikroTik)"
        if settings.SIMULATE_DOWNTIME
        else f"{settings.ROUTER_NAME} (PC Probe - Pre-MikroTik Integration)"
    )

    print("=" * 60)
    print(settings.APP_NAME)
    print("=" * 60)
    print(f"Router label: {settings.ROUTER_NAME}")
    print(f"Router IP (configured): {settings.ROUTER_IP}")
    print(f"Monitored target IP: {target_ip}")
    print(f"Simulate downtime: {settings.SIMULATE_DOWNTIME}")
    print(f"Screenshot on downtime: {settings.CAPTURE_SCREENSHOT_ON_DOWNTIME}")
    print(f"Monitoring interval: {settings.MONITORING_INTERVAL} seconds")
    print(f"Downtime threshold: {settings.DOWNTIME_THRESHOLD} failures")

    notifier = TelegramNotifier()
    db = SessionLocal()

    try:
        repository = IncidentRepository(db)
        detector = DowntimeDetector(
            threshold=settings.DOWNTIME_THRESHOLD,
            repository=repository,
            router_name=source_label,
            router_ip=target_ip,
            notifier=notifier,
            capture_screenshot=settings.CAPTURE_SCREENSHOT_ON_DOWNTIME,
        )

        print("\nMONITORING STARTED")
        print("Press Ctrl+C to stop.\n")

        while True:
            check_started = time.monotonic()
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            status_message = check_target_status(
                target_ip=target_ip,
                simulate_down=settings.SIMULATE_DOWNTIME,
                timestamp=timestamp,
            )

            event = {
                "timestamp": timestamp,
                "router": source_label,
                "message": status_message,
            }

            detector.process_event(event)

            elapsed = time.monotonic() - check_started
            remaining = max(0, settings.MONITORING_INTERVAL - elapsed)
            time.sleep(remaining)

    except KeyboardInterrupt:
        print("\nMonitoring stopped by user.")

    finally:
        db.close()
        print("Database connection closed.")


if __name__ == "__main__":
    main()