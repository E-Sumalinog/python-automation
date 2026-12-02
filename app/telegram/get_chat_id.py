
import asyncio
import os

from dotenv import load_dotenv
from telegram import Bot


load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")


async def main():

    if not TOKEN or TOKEN == "YOUR_NEW_PRIVATE_TOKEN":
        print("ERROR: Check TELEGRAM_BOT_TOKEN in .env")
        return

    async with Bot(token=TOKEN) as bot:

        me = await bot.get_me()

        print(f"Connected bot: @{me.username}")

        webhook = await bot.get_webhook_info()

        print(f"Webhook configured: {bool(webhook.url)}")

        if webhook.url:
            print("A webhook is configured. We need to investigate it.")
            return

        print("\nChecking incoming Telegram messages...")

        updates = await bot.get_updates(
            timeout=10,
            limit=10,
        )

        if not updates:
            print("No pending messages received.")
            print("Send a new message to your bot and retry.")
            return

        for update in updates:

            if update.message:

                chat = update.message.chat

                print("\nMESSAGE RECEIVED!")
                print(f"Chat ID: {chat.id}")
                print(f"Message: {update.message.text}")

                return

        print("Updates received, but no ordinary message was found.")


if __name__ == "__main__":
    asyncio.run(main())
