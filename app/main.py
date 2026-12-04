import signal
import time
from datetime import datetime

from icmplib import ping

from app.config import settings
from app.database.connection import SessionLocal
from app.database.incident_repository import IncidentRepository
from app.mikrotik.api_client import MikroTikApiClient, MikroTikApiError
from app.monitoring.downtime_detector import DowntimeDetector
from app.telegram.notifier import TelegramNotifier


def _get_target_ips() -> list[str]:
    raw = getattr(settings, "SERVER_IPS", None)
    if isinstance(raw, list) and raw:
        return raw
    return [settings.SERVER_IP]


def check_targets_status(
    target_ips: list[str],
    simulate_down: bool,
    timestamp: str,
    api_client: MikroTikApiClient | None = None,
) -> str:
    if simulate_down:
        print(f"[SIMULATED DOWN] {timestamp} | Targets: {', '.join(target_ips)}")
        return "gateway unreachable"

    failed_ips: list[str] = []

    for ip in target_ips:
        if api_client is not None:
            try:
                res = api_client.ping_target(ip, count=1)
                mode_tag = "MIKROTIK-MOCK" if api_client.mock_mode else "MIKROTIK-API"
                if res.reachable:
                    rtt_text = f"{res.rtt_ms:.2f} ms" if res.rtt_ms is not None else "n/a"
                    print(f"[{mode_tag} ONLINE] {timestamp} | Target: {ip} | RTT: {rtt_text}")
                else:
                    failed_ips.append(ip)
                    print(
                        f"[{mode_tag} TIMEOUT] {timestamp} | "
                        f"Target: {ip} | Status: {res.raw_status}"
                    )
            except MikroTikApiError as error:
                failed_ips.append(ip)
                print(f"[MIKROTIK API ERROR] {timestamp} | Target: {ip} | {error}")
        else:
            try:
                result = ping(ip, count=1, timeout=2, privileged=False)
                if result.is_alive:
                    print(
                        f"[PC ONLINE] {timestamp} | "
                        f"Target: {ip} | RTT: {result.avg_rtt:.2f} ms"
                    )
                else:
                    failed_ips.append(ip)
                    print(f"[PC FAILED CHECK] {timestamp} | Target: {ip} did not respond")
            except Exception as error:
                failed_ips.append(ip)
                print(f"[PC PING ERROR] {timestamp} | Target: {ip} | {error}")

    return "gateway unreachable" if failed_ips else "gateway reachable"


def main():
    target_ips = _get_target_ips()
    primary_target = target_ips[0]

    reminder_interval = int(getattr(settings, "ALERT_REMINDER_INTERVAL", 30))
    recovery_threshold = int(getattr(settings, "RECOVERY_THRESHOLD", 2))

    use_mikrotik_api = settings.MIKROTIK_API_ENABLED and not settings.SIMULATE_DOWNTIME
    api_client: MikroTikApiClient | None = None

    if use_mikrotik_api:
        api_client = MikroTikApiClient(
            host=settings.MIKROTIK_HOST,
            port=settings.MIKROTIK_API_PORT,
            username=settings.MIKROTIK_USER,
            password=settings.MIKROTIK_PASSWORD,
            use_ssl=settings.MIKROTIK_USE_SSL,
            timeout=settings.MIKROTIK_API_TIMEOUT,
            mock_mode=settings.MIKROTIK_MOCK_MODE,
            mock_simulate_timeout=settings.MIKROTIK_MOCK_SIMULATE_TIMEOUT,
        )
        try:
            api_client.connect()
        except MikroTikApiError as error:
            print(f"[MIKROTIK CONNECT ERROR] {error}")
            if not settings.MIKROTIK_MOCK_MODE:
                print("[FALLBACK] Continuing with local PC ping check.")
                api_client = None

    source_label = (
        f"{settings.ROUTER_NAME} (Simulated Downtime)"
        if settings.SIMULATE_DOWNTIME
        else (
            f"{settings.ROUTER_NAME} (MikroTik API Mock)"
            if api_client and api_client.mock_mode
            else (
                f"{settings.ROUTER_NAME} (MikroTik RouterOS API Live)"
                if api_client
                else f"{settings.ROUTER_NAME} (PC Fallback)"
            )
        )
    )

    print("=" * 60)
    print(settings.APP_NAME)
    print("=" * 60)
    print(f"Router label: {settings.ROUTER_NAME}")
    print(f"RouterOS host/port: {settings.MIKROTIK_HOST}:{settings.MIKROTIK_API_PORT}")
    print(f"MikroTik API enabled: {settings.MIKROTIK_API_ENABLED}")
    print(f"MikroTik mock mode: {settings.MIKROTIK_MOCK_MODE}")
    print(f"Monitored target IP(s): {', '.join(target_ips)}")
    print(f"Simulate downtime: {settings.SIMULATE_DOWNTIME}")
    print(f"Screenshot on downtime: {settings.CAPTURE_SCREENSHOT_ON_DOWNTIME}")
    print(f"Monitoring interval: {settings.MONITORING_INTERVAL} seconds")
    print(f"Downtime threshold: {settings.DOWNTIME_THRESHOLD} failures")
    print(f"Reminder interval: {reminder_interval} seconds")
    print(f"Recovery threshold: {recovery_threshold} consecutive successes")

    notifier = TelegramNotifier()
    db = SessionLocal()
    stop_requested = False

    def _handle_sigint(signum, frame):
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_sigint)

    try:
        repository = IncidentRepository(db)
        detector = DowntimeDetector(
            threshold=settings.DOWNTIME_THRESHOLD,
            repository=repository,
            router_name=source_label,
            router_ip=primary_target,
            notifier=notifier,
            capture_screenshot=settings.CAPTURE_SCREENSHOT_ON_DOWNTIME,
            reminder_interval=reminder_interval,
            recovery_threshold=recovery_threshold,
        )

        print("\nMONITORING STARTED (LIVE STREAM)")
        print("Press Ctrl+C to stop.\n")

        if api_client is not None and not settings.SIMULATE_DOWNTIME:
            mode_tag = "MIKROTIK-MOCK" if api_client.mock_mode else "MIKROTIK-LIVE"
            for res in api_client.listen_ping(
                primary_target,
                interval_sec=1.0,
                stop_check=lambda: stop_requested,
            ):
                if stop_requested:
                    break
                now_dt = datetime.now()
                timestamp = now_dt.strftime("%Y-%m-%d %H:%M:%S")
                if res.reachable:
                    rtt_text = f"{res.rtt_ms:.2f} ms" if res.rtt_ms is not None else "n/a"
                    print(f"[{mode_tag} ONLINE] {timestamp} | Target: {res.ip} | RTT: {rtt_text}")
                    status_message = "gateway reachable"
                else:
                    print(
                        f"[{mode_tag} TIMEOUT] {timestamp} | "
                        f"Target: {res.ip} | Status: {res.raw_status}"
                    )
                    status_message = "gateway unreachable"

                detector.process_event(
                    {
                        "timestamp": timestamp,
                        "observed_at": now_dt,
                        "router": source_label,
                        "target_ip": res.ip,
                        "message": status_message,
                    }
                )
        else:
            while not stop_requested:
                check_started = time.monotonic()
                now_dt = datetime.now()
                timestamp = now_dt.strftime("%Y-%m-%d %H:%M:%S")

                status_message = check_targets_status(
                    target_ips=target_ips,
                    simulate_down=settings.SIMULATE_DOWNTIME,
                    timestamp=timestamp,
                    api_client=api_client,
                )

                event = {
                    "timestamp": timestamp,
                    "observed_at": now_dt,
                    "router": source_label,
                    "target_ip": primary_target,
                    "message": status_message,
                }

                detector.process_event(event)

                elapsed = time.monotonic() - check_started
                remaining = max(0, settings.MONITORING_INTERVAL - elapsed)
                time.sleep(remaining)

    except KeyboardInterrupt:
        print("\nMonitoring stopped by user.")

    finally:
        if api_client is not None:
            api_client.close()
        db.close()
        print("Database connection closed.")


if __name__ == "__main__":
    main()