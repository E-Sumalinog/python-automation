import os
from dotenv import load_dotenv

load_dotenv()

APP_NAME = os.getenv("APP_NAME", "MikroTik Monitoring System")
APP_ENV = os.getenv("APP_ENV", "development")
DEBUG = os.getenv("DEBUG", "true").lower() == "true"

MONITORING_INTERVAL = int(os.getenv("MONITORING_INTERVAL", "5"))
DOWNTIME_THRESHOLD = int(os.getenv("DOWNTIME_THRESHOLD", "3"))

ROUTER_NAME = os.getenv("ROUTER_NAME", "MikroTik hAP lite")
ROUTER_IP = os.getenv("ROUTER_IP", "192.168.100.1")

SERVER_IP = os.getenv("SERVER_IP", "10.22.0.254")
SIMULATE_DOWNTIME = os.getenv("SIMULATE_DOWNTIME", "false").lower() == "true"
CAPTURE_SCREENSHOT_ON_DOWNTIME = (
    os.getenv("CAPTURE_SCREENSHOT_ON_DOWNTIME", "true").lower() == "true"
)

MIKROTIK_HOST = os.getenv("MIKROTIK_HOST", ROUTER_IP)
MIKROTIK_API_PORT = int(os.getenv("MIKROTIK_API_PORT", "8728"))
MIKROTIK_SSH_PORT = int(os.getenv("MIKROTIK_SSH_PORT", "22"))
MIKROTIK_USER = os.getenv("MIKROTIK_USER", "admin")
MIKROTIK_PASSWORD = os.getenv("MIKROTIK_PASSWORD", "")

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")