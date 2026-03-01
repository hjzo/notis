"""Main tennis monitor bot with scheduling."""

import asyncio
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    from scraper import AvailabilityResult

from config import Config, get_config
from notifier import TelegramNotifier
from scraper import AvailabilityResult, ClassSession, ClassTimeSlot, TennisScraper
from state import StateManager


class TennisMonitorBot:
    """Main bot for monitoring tennis availability."""

    def __init__(self, config: Optional[Config] = None):
        self.config = config or get_config()
        self.scraper = TennisScraper(self.config)
        self.notifier = TelegramNotifier(self.config)
        self.state_manager = StateManager(self._get_state_file())
        self._running = False

    def _get_state_file(self) -> str:
        """Get the path to the state file."""
        return str(Path(__file__).parent.parent / "state.json")

    async def check_availability(self) -> Dict[str, AvailabilityResult]:
        """Run availability check for all programs."""
        return await self.scraper.check_all_availability()

    async def process_changes(
        self, results: Dict[str, AvailabilityResult]
    ) -> tuple[List[ClassSession], List[ClassTimeSlot], List[ClassTimeSlot]]:
        """Process availability changes and send notifications."""
        all_sessions: List[ClassSession] = []
        all_slots: List[ClassTimeSlot] = []

        for program_id, result in results.items():
            all_sessions.extend(result.sessions)
            all_slots.extend(result.class_slots)

        new_sessions = self.state_manager.get_new_sessions(all_sessions)
        newly_unavailable_slots = self.state_manager.get_newly_unavailable_slots(
            all_slots
        )
        new_slots = self.state_manager.get_newly_available_slots(all_slots)

        if new_sessions or new_slots or newly_unavailable_slots:
            print(
                "Found "
                f"{len(new_sessions)} new sessions, "
                f"{len(new_slots)} new available slots, "
                f"{len(newly_unavailable_slots)} newly unavailable slots"
            )
            await self.notifier.send_status_summary(
                new_sessions, new_slots, newly_unavailable_slots
            )

        self.state_manager.update_state(results)

        return new_sessions, new_slots, newly_unavailable_slots

    async def run_check(self):
        """Run a single availability check."""
        print(f"\n[{datetime.now().isoformat()}] Running availability check...")

        try:
            results = await self.check_availability()
            await self.process_changes(results)
            print(f"Check completed at {datetime.now().isoformat()}")
        except Exception as e:
            print(f"Error during availability check: {e}")
            await self.notifier.send_message(
                f"⚠️ Error checking tennis availability: {e}"
            )

    async def run_continuous(self, interval_hours: int = 1):
        """Run continuous monitoring with specified interval."""
        self._running = True
        interval_seconds = interval_hours * 3600

        print(f"Starting Tennis Monitor Bot (checking every {interval_hours} hour(s))")
        print(f"Monitoring programs: {', '.join(self.config.program_ids)}")

        if not await self.notifier.test_connection():
            print("Failed to connect to Telegram. Exiting.")
            return

        while self._running:
            await self.run_check()
            await asyncio.sleep(interval_seconds)

    def stop(self):
        """Stop the continuous monitoring."""
        self._running = False

    async def close(self):
        """Clean up resources."""
        await self.scraper.close()


async def run_single_check(config: Optional[Config] = None):
    """Run a single availability check and exit."""
    if config is None:
        config = get_config()
    bot = TennisMonitorBot(config)
    try:
        await bot.run_check()
    finally:
        await bot.close()


async def run_monitor(config: Optional[Config] = None, interval_hours: int = 1):
    """Run continuous monitoring."""
    if config is None:
        config = get_config()
    bot = TennisMonitorBot(config)
    try:
        await bot.run_continuous(interval_hours)
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        await bot.close()


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Tennis on the Lake Availability Monitor"
    )
    parser.add_argument(
        "--check", "-c", action="store_true", help="Run a single check and exit"
    )
    parser.add_argument(
        "--interval",
        "-i",
        type=int,
        default=1,
        help="Check interval in hours (default: 1)",
    )
    parser.add_argument(
        "--env",
        type=str,
        default=".env",
        help="Path to project .env file (non-Telegram settings)",
    )

    args = parser.parse_args()

    config = get_config(args.env)

    if not config.is_configured():
        print(
            "Error: Telegram credentials not configured in "
            "/home/geupelo/notis/.env.telegram"
        )
        sys.exit(1)

    if args.check:
        asyncio.run(run_single_check(config))
    else:
        asyncio.run(run_monitor(config, args.interval))


if __name__ == "__main__":
    main()
