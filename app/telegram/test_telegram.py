
import asyncio

from app.telegram.notifier import TelegramNotifier


async def main():

    notifier = TelegramNotifier()

    message = (
        "MIKROTIK MONITORING SYSTEM\n\n"
        "Telegram integration successful!\n\n"
        "Status: ONLINE\n"
        "Monitoring: Ready for testing"
    )

    await notifier.send_message(message)


if __name__ == "__main__":
    asyncio.run(main())
