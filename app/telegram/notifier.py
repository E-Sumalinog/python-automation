import asyncio
import json
from datetime import datetime
from pathlib import Path

from telegram import Bot

from app.config import settings

QUEUE_FILE = Path(__file__).resolve().parents[2] / "logs" / "pending_telegram.json"


class TelegramNotifier:

    def __init__(self):
        self.token = settings.TELEGRAM_BOT_TOKEN
        self.chat_id = settings.TELEGRAM_CHAT_ID

        if not self.token:
            raise ValueError("Telegram bot token is missing from .env")
        if not self.chat_id:
            raise ValueError("Telegram chat ID is missing from .env")

        QUEUE_FILE.parent.mkdir(parents=True, exist_ok=True)

    async def _send_message_async(self, message: str):
        async with Bot(token=self.token) as bot:
            await bot.send_message(chat_id=self.chat_id, text=message)

    async def _send_photo_async(self, photo_path: str | Path, caption: str | None = None):
        async with Bot(token=self.token) as bot:
            with open(photo_path, "rb") as photo:
                await bot.send_photo(
                    chat_id=self.chat_id,
                    photo=photo,
                    caption=caption,
                )

    async def _send_document_async(
        self, document_path: str | Path, caption: str | None = None
    ):
        async with Bot(token=self.token) as bot:
            with open(document_path, "rb") as document:
                await bot.send_document(
                    chat_id=self.chat_id,
                    document=document,
                    caption=caption,
                )

    def _load_queue(self) -> list[dict]:
        if not QUEUE_FILE.exists():
            return []
        try:
            data = json.loads(QUEUE_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []

    def _save_queue(self, items: list[dict]):
        QUEUE_FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")

    def enqueue_message(self, message: str, photo_path: str | None = None):
        items = self._load_queue()
        items.append(
            {
                "text": message,
                "photo_path": photo_path,
                "queued_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        self._save_queue(items)

    def _deliver_item(self, item: dict):
        text = item.get("text", "")
        photo_path = item.get("photo_path")

        if photo_path and Path(photo_path).exists():
            asyncio.run(self._send_photo_async(photo_path, caption=text or None))
        elif text:
            asyncio.run(self._send_message_async(text))

    def flush_pending(self) -> int:
        items = self._load_queue()
        if not items:
            return 0

        remaining = []
        sent_count = 0

        for idx, item in enumerate(items):
            try:
                self._deliver_item(item)
                sent_count += 1
            except Exception:
                remaining = items[idx:]
                break

        self._save_queue(remaining)
        return sent_count

    def send_message_sync(self, message: str, queue_on_fail: bool = True) -> bool:
        try:
            self.flush_pending()
            asyncio.run(self._send_message_async(message))
            return True
        except Exception as error:
            print(f"[TELEGRAM ERROR] {error}")
            if queue_on_fail:
                self.enqueue_message(message)
                print("[TELEGRAM QUEUE] Saved message for retry when internet returns.")
            return False

    def send_photo_sync(
        self,
        photo_path: str | Path,
        caption: str | None = None,
        queue_on_fail: bool = True,
    ) -> bool:
        try:
            self.flush_pending()
            asyncio.run(self._send_photo_async(photo_path, caption=caption))
            return True
        except Exception as error:
            print(f"[TELEGRAM PHOTO ERROR] {error}")
            if queue_on_fail:
                fallback_text = caption or "Downtime alert screenshot"
                self.enqueue_message(fallback_text, photo_path=str(photo_path))
                print("[TELEGRAM QUEUE] Saved photo + report for retry when internet returns.")
            return False

    def send_document_sync(
        self,
        document_path: str | Path,
        caption: str | None = None,
    ) -> bool:
        try:
            self.flush_pending()
            asyncio.run(self._send_document_async(document_path, caption=caption))
            return True
        except Exception as error:
            print(f"[TELEGRAM DOC ERROR] {error}")
            return False