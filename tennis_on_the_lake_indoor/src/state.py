"""State management for tracking availability changes."""

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Dict, List, Optional

if TYPE_CHECKING:
    from scraper import AvailabilityResult

from scraper import ClassSession, ClassTimeSlot


@dataclass
class StateData:
    """Complete state for availability tracking."""

    last_check: str
    known_sessions: Dict[str, List[str]] = field(default_factory=dict)
    known_available_slots: Dict[str, List[str]] = field(default_factory=dict)
    notified_new_sessions: List[str] = field(default_factory=list)
    notified_available_slots: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "StateData":
        return cls(
            last_check=data.get("last_check", ""),
            known_sessions=data.get("known_sessions", {}),
            known_available_slots=data.get("known_available_slots", {}),
            notified_new_sessions=data.get("notified_new_sessions", []),
            notified_available_slots=data.get("notified_available_slots", {}),
        )

    def to_dict(self) -> dict:
        return {
            "last_check": self.last_check,
            "known_sessions": self.known_sessions,
            "known_available_slots": self.known_available_slots,
            "notified_new_sessions": self.notified_new_sessions,
            "notified_available_slots": self.notified_available_slots,
        }


class StateManager:
    """Manages persistent state for availability tracking."""

    def __init__(self, state_file: str = "state.json"):
        self.state_file = Path(state_file)
        self.state: StateData = self._load_state()

    def _load_state(self) -> StateData:
        """Load state from file."""
        if self.state_file.exists():
            try:
                with open(self.state_file, "r") as f:
                    data = json.load(f)
                return StateData.from_dict(data)
            except Exception as e:
                print(f"Error loading state: {e}")
        return StateData(last_check=datetime.now().isoformat())

    def save_state(self):
        """Save state to file."""
        with open(self.state_file, "w") as f:
            json.dump(self.state.to_dict(), f, indent=2)

    def generate_slot_key(self, slot: ClassTimeSlot) -> str:
        """Generate unique key for a slot."""
        return f"{slot.program_id}:{slot.session_id}:{slot.day_of_week}:{slot.time}"

    def generate_session_key(self, session: ClassSession) -> str:
        """Generate unique key for a session."""
        return f"{session.program_id}:{session.session_id}"

    def get_new_sessions(
        self, current_sessions: List[ClassSession]
    ) -> List[ClassSession]:
        """Find sessions that are new since last check."""
        new_sessions = []
        for session in current_sessions:
            key = self.generate_session_key(session)
            if key not in self.state.notified_new_sessions:
                new_sessions.append(session)
        return new_sessions

    def get_newly_available_slots(
        self, current_slots: List[ClassTimeSlot]
    ) -> List[ClassTimeSlot]:
        """Find slots that are newly available since last check."""
        newly_available = []
        for slot in current_slots:
            key = self.generate_slot_key(slot)
            if slot.available:
                if key not in self.state.notified_available_slots:
                    newly_available.append(slot)
            if slot.available:
                self.state.notified_available_slots[key] = "available"
            else:
                if key in self.state.notified_available_slots:
                    del self.state.notified_available_slots[key]
        return newly_available

    def get_newly_unavailable_slots(
        self, current_slots: List[ClassTimeSlot]
    ) -> List[ClassTimeSlot]:
        """Find slots that are newly unavailable since last check."""
        newly_unavailable = []
        for slot in current_slots:
            key = self.generate_slot_key(slot)
            if not slot.available and key in self.state.notified_available_slots:
                newly_unavailable.append(slot)
        return newly_unavailable

    def update_state(self, results: Dict[str, "AvailabilityResult"]):
        """Update state with current availability."""
        self.state.last_check = datetime.now().isoformat()

        all_sessions = []
        all_slots = []

        for program_id, result in results.items():
            all_sessions.extend(result.sessions)
            all_slots.extend(result.class_slots)

            if program_id not in self.state.known_sessions:
                self.state.known_sessions[program_id] = []

            session_keys = set()
            for session in result.sessions:
                key = self.generate_session_key(session)
                session_keys.add(key)
                if key not in self.state.notified_new_sessions:
                    self.state.notified_new_sessions.append(key)

            self.state.known_sessions[program_id] = list(session_keys)

        self.get_new_sessions(all_sessions)
        self.get_newly_available_slots(all_slots)

        self.save_state()

    def mark_session_notified(self, session: ClassSession):
        """Mark a session as notified."""
        key = self.generate_session_key(session)
        if key not in self.state.notified_new_sessions:
            self.state.notified_new_sessions.append(key)
            self.save_state()

    def mark_slot_notified(self, slot: ClassTimeSlot):
        """Mark a slot as notified."""
        key = self.generate_slot_key(slot)
        self.state.notified_available_slots[key] = datetime.now().isoformat()
        self.save_state()

    def get_last_check_time(self) -> Optional[datetime]:
        """Get the last check timestamp."""
        if self.state.last_check:
            try:
                return datetime.fromisoformat(self.state.last_check)
            except ValueError:
                return None
        return None


def load_state(state_file: str = "state.json") -> StateManager:
    """Load state manager from file."""
    return StateManager(state_file)


def save_state_data(state_data: StateData, state_file: str = "state.json"):
    """Save state data to file."""
    with open(state_file, "w") as f:
        json.dump(state_data.to_dict(), f, indent=2)
