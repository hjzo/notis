"""Quick status command for monitored tennis programs."""

import asyncio
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Tuple

from config import get_config
from scraper import AvailabilityResult, TennisScraper


def _label_for_program(program_id: str, fallback_name: str) -> str:
    if program_id == "4":
        return "3.7+"
    if program_id == "23":
        return "4.0-4.5+"
    return fallback_name


def _format_slots(result: AvailabilityResult) -> List[Tuple[str, str, str]]:
    # Keep one entry per session/day/time in case duplicate rows appear.
    deduped = {
        (slot.session_name, slot.day_of_week, slot.time) for slot in result.class_slots
    }
    return sorted(deduped, key=lambda item: (item[0], item[1], item[2]))


async def _run() -> int:
    config = get_config(".env")
    scraper = TennisScraper(config)

    try:
        results: Dict[str, AvailabilityResult] = await scraper.check_all_availability()
    finally:
        await scraper.close()

    checked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"Last checked: {checked_at}")

    for program_id in config.program_ids:
        result = results.get(program_id)
        if result is None:
            print(f"{program_id}: no data")
            continue

        label = _label_for_program(program_id, result.program_name)
        slots = _format_slots(result)
        session_names = sorted({session.session_name for session in result.sessions})
        session_count = len(session_names)
        slot_count = len(slots)

        availability = "available" if slot_count > 0 else "none available"
        print(
            f"{label}: {availability} "
            f"({slot_count} filtered slot(s), {session_count} session(s))"
        )

        if slot_count == 0:
            continue

        by_session = defaultdict(list)
        for session_name, day_of_week, time in slots:
            by_session[session_name].append((day_of_week, time))

        for session_name in sorted(by_session.keys()):
            slot_strings = [f"{day} {time}" for day, time in by_session[session_name]]
            print(f"  - {session_name}: {', '.join(slot_strings)}")

    return 0


def main() -> None:
    raise SystemExit(asyncio.run(_run()))


if __name__ == "__main__":
    main()
