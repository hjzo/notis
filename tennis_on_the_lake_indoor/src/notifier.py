"""Telegram notification module."""

import asyncio
import os
from pathlib import Path
from typing import List, Optional

from telegram import Bot
from telegram.error import TelegramError

from config import Config
from scraper import ClassSession, ClassTimeSlot


class TelegramNotifier:
    """Sends Telegram notifications for tennis availability."""

    def __init__(self, config: Config):
        self.config = config
        self.bot: Optional[Bot] = None

    def _get_bot(self) -> Bot:
        """Get or create Telegram bot instance."""
        if self.bot is None:
            self.bot = Bot(token=self.config.telegram_bot_token)
        return self.bot

    async def send_message(self, text: str) -> bool:
        """Send a message to Telegram."""
        try:
            bot = self._get_bot()
            await bot.send_message(
                chat_id=self.config.telegram_chat_id, text=text, parse_mode="HTML"
            )
            print(f"Telegram message sent: {text[:100]}...")
            return True
        except TelegramError as e:
            print(f"Error sending Telegram message: {e}")
            return False

    def format_session_alert(self, session: ClassSession) -> str:
        """Format a new session alert message."""
        start_date = session.start_date or "Unknown dates"
        return (
            f"🎾 <b>New Tennis Session Available!</b>\n\n"
            f"<b>Program:</b> {session.program_name}\n"
            f"<b>Session:</b> {session.session_name}\n"
            f"<b>Dates:</b> {start_date}\n\n"
            f"Check the website for class times and availability!"
        )

    def format_slot_alert(self, slot: ClassTimeSlot) -> str:
        """Format a class slot availability alert."""
        status_emoji = "🟢" if slot.available else "🔴"
        time_period = "Evening" if slot.is_evening else "Weekend"
        session_dates = slot.session_start_date or "Unknown dates"
        title_line = f"<b>Class:</b> {slot.title}\n" if slot.title else ""

        return (
            f"{status_emoji} <b>Tennis Class Spot Open!</b>\n\n"
            f"<b>Program:</b> {slot.program_name}\n"
            f"<b>Session:</b> {slot.session_name}\n"
            f"<b>Dates:</b> {session_dates}\n"
            f"{title_line}"
            f"<b>Day:</b> {slot.day_of_week}\n"
            f"<b>Time:</b> {slot.time} ({time_period})\n"
            f"<b>Status:</b> {'Available' if slot.available else 'Full'}\n\n"
            f'<a href="{slot.booking_url}">Book Now</a>'
        )

    async def notify_new_session(self, session: ClassSession) -> bool:
        """Send notification for a new session."""
        message = self.format_session_alert(session)
        return await self.send_message(message)

    async def notify_new_slot(self, slot: ClassTimeSlot) -> bool:
        """Send notification for a newly available slot."""
        message = self.format_slot_alert(slot)
        return await self.send_message(message)

    async def notify_multiple_slots(self, slots: List[ClassTimeSlot]) -> bool:
        """Send notification for multiple newly available slots."""
        if not slots:
            return True

        if len(slots) == 1:
            return await self.notify_new_slot(slots[0])

        message_parts = [f"🎾 <b>Multiple Tennis Spots Now Available!</b>\n\n"]

        for slot in slots:
            status_emoji = "🟢"
            session_dates = slot.session_start_date or "Unknown dates"
            message_parts.append(
                f"{status_emoji} {slot.program_name}\n"
                f"   {slot.day_of_week} @ {slot.time}\n"
                f"   {slot.session_name} ({session_dates})\n\n"
            )

        message = "".join(message_parts)
        return await self.send_message(message)

    async def send_status_summary(
        self,
        new_sessions: List[ClassSession],
        new_slots: List[ClassTimeSlot],
        newly_unavailable_slots: List[ClassTimeSlot],
    ) -> bool:
        """Send a summary of all changes."""
        if not new_sessions and not new_slots and not newly_unavailable_slots:
            print("No changes detected, skipping notification")
            return True

        message = "🎾 <b>Tennis Availability Update</b>\n\n"

        if new_sessions:
            message += "<b>New Sessions:</b>\n"
            for session in new_sessions:
                start_date = session.start_date or "Unknown dates"
                message += f"• {session.session_name} ({start_date}) - {session.program_name}\n"
            message += "\n"

        if new_slots:
            message += "<b>🟢 Available Spots:</b>\n"
            for slot in new_slots:
                session_dates = slot.session_start_date or "Unknown dates"
                message += f"• {slot.day_of_week} @ {slot.time} ({slot.program_name}, {slot.session_name} {session_dates})\n"
            message += "\n"

        if newly_unavailable_slots:
            message += "<b>🔴 Spots Now Full:</b>\n"
            for slot in newly_unavailable_slots:
                session_dates = slot.session_start_date or "Unknown dates"
                message += f"• {slot.day_of_week} @ {slot.time} ({slot.program_name}, {slot.session_name} {session_dates})\n"
            message += "\n"

        message += (
            f"Booking link: {self.config.base_url}{self.config.registration_path}"
        )

        return await self.send_message(message)

    async def test_connection(self) -> bool:
        """Test the Telegram connection."""
        try:
            bot = self._get_bot()
            me = await bot.get_me()
            print(f"Connected to Telegram bot: {me.username}")
            return True
        except TelegramError as e:
            print(f"Telegram connection test failed: {e}")
            return False


async def send_availability_alerts(
    new_sessions: List[ClassSession],
    new_slots: List[ClassTimeSlot],
    newly_unavailable_slots: List[ClassTimeSlot],
    config: Optional[Config] = None,
) -> bool:
    """Send alerts for new sessions and slots."""
    if config is None:
        from config import get_config

        config = get_config()

    notifier = TelegramNotifier(config)
    return await notifier.send_status_summary(
        new_sessions, new_slots, newly_unavailable_slots
    )


if __name__ == "__main__":

    async def main():
        from config import get_config

        config = get_config()

        if not config.is_configured():
            print("Error: Telegram credentials not configured")
            return

        notifier = TelegramNotifier(config)
        await notifier.test_connection()

    asyncio.run(main())
