import tempfile
import unittest
from pathlib import Path

from scraper import ClassTimeSlot
from state import StateManager


def _make_slot(available: bool) -> ClassTimeSlot:
    return ClassTimeSlot(
        program_id="4",
        program_name="Advanced Intermediate 3.7+ (Adult)",
        session_id="10",
        session_name="Session 10",
        session_start_date="February 2 - March 1",
        day_of_week="Tuesday",
        time="6:00pm",
        is_evening=True,
        is_weekend=False,
        available=available,
        booking_url="https://example.com/book",
        title="Tennis Class",
        time_range="6:00pm - 7:30pm",
        price="$100",
        location="Indoor Courts",
    )


class TestStateTransitions(unittest.TestCase):
    def test_newly_available_slot_is_detected(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_file = Path(tmpdir) / "state.json"
            manager = StateManager(str(state_file))

            slot = _make_slot(available=True)
            newly_available = manager.get_newly_available_slots([slot])

            self.assertEqual(len(newly_available), 1)
            self.assertTrue(newly_available[0].available)

    def test_newly_unavailable_slot_is_detected_after_available(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            state_file = Path(tmpdir) / "state.json"
            manager = StateManager(str(state_file))

            available_slot = _make_slot(available=True)
            _ = manager.get_newly_available_slots([available_slot])

            unavailable_slot = _make_slot(available=False)
            newly_unavailable = manager.get_newly_unavailable_slots([unavailable_slot])

            self.assertEqual(len(newly_unavailable), 1)
            self.assertFalse(newly_unavailable[0].available)


if __name__ == "__main__":
    unittest.main()
