"""Configuration loading module."""

import os
from pathlib import Path
from typing import List, Union

from dotenv import load_dotenv


class Config:
    """Configuration management for the tennis monitor bot."""

    def __init__(self, env_path: Union[str, Path] = ".env"):
        self._project_root = Path(__file__).resolve().parent.parent
        self._repo_root = self._project_root.parent
        self._shared_telegram_env = self._repo_root / ".env.telegram"
        self._env_path = self._resolve_env_path(env_path)
        self._load_env_files()

    def _resolve_env_path(self, env_path: Union[str, Path]) -> Path:
        env_path_obj = Path(env_path)
        if env_path_obj.is_absolute():
            return env_path_obj
        return self._project_root / env_path_obj

    def _load_env_files(self) -> None:
        if self._shared_telegram_env.exists():
            load_dotenv(self._shared_telegram_env)

        if self._env_path.exists():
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
