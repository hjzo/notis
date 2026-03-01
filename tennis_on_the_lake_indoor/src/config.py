"""Configuration loading module."""

import os
from pathlib import Path
from typing import List

from dotenv import load_dotenv


class Config:
    """Configuration management for the tennis monitor bot."""

    def __init__(self, env_path: str = ".env"):
        if isinstance(env_path, Path):
            env_path = str(env_path)
        self._env_path = env_path
        load_dotenv(self._env_path)

    @property
    def telegram_bot_token(self) -> str:
        return os.getenv("TELEGRAM_BOT_TOKEN", "")

    @property
    def telegram_chat_id(self) -> str:
        return os.getenv("TELEGRAM_CHAT_ID", "")

    @property
    def venue_id(self) -> str:
        return os.getenv("TENNIS_VENUE_ID", "8")

    @property
    def program_ids(self) -> List[str]:
        ids = os.getenv("TENNIS_PROGRAM_IDS", "4,23")
        return [pid.strip() for pid in ids.split(",")]

    @property
    def check_interval_hours(self) -> int:
        return int(os.getenv("CHECK_INTERVAL_HOURS", "1"))

    @property
    def min_session_number(self) -> int:
        return int(os.getenv("TENNIS_MIN_SESSION_NUMBER", "10"))

    @property
    def playwright_browser(self) -> str:
        return os.getenv("PLAYWRIGHT_BROWSER", "chromium")

    @property
    def headless_mode(self) -> bool:
        return os.getenv("HEADLESS_MODE", "true").lower() == "true"

    @property
    def base_url(self) -> str:
        return "https://tennisonthelake.intennis.com.au"

    @property
    def registration_path(self) -> str:
        return "/secure/customer/registration/v1/public"

    def is_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)


def get_config(env_path: str = ".env") -> Config:
    return Config(env_path)
