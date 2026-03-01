import asyncio
import base64
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from html import escape
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple
from urllib.parse import quote

import pytz
import requests
from dotenv import load_dotenv
from icalendar import Calendar, Event
from telegram import Bot
from telegram.error import TelegramError

CHICAGO_TZ = pytz.timezone("America/Chicago")
CHICAGO_LAT = 41.8781
CHICAGO_LON = -87.6298
SEARCH_RADIUS_MILES = 25
MONTHS_AHEAD = 9
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
REPO_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SHARED_TELEGRAM_ENV_FILE = REPO_ROOT / ".env.telegram"
PROJECT_ENV_FILE = PROJECT_ROOT / ".env"
STATE_FILE = Path(__file__).resolve().parent.parent / "data" / "events.json"
ICAL_FILE = Path(__file__).resolve().parent.parent / "data" / "events.ics"
RUN_LOG_FILE = Path(__file__).resolve().parent.parent / "data" / "run_log.json"


@dataclass(frozen=True)
class AppleMusicConfig:
    team_id: str
    key_id: str
    private_key_path: str
    user_token: str


@dataclass(frozen=True)
class BandsintownConfig:
    app_id: str


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str
    chat_id: str


@dataclass(frozen=True)
class EventRecord:
    event_id: str
    artist: str
    date: str
    venue: str
    city: str
    url: str
    source: str


class ConfigError(RuntimeError):
    pass


def load_environment() -> None:
    if SHARED_TELEGRAM_ENV_FILE.exists():
        load_dotenv(SHARED_TELEGRAM_ENV_FILE)

    if PROJECT_ENV_FILE.exists():
        load_dotenv(PROJECT_ENV_FILE)


def load_config() -> Tuple[AppleMusicConfig, BandsintownConfig, TelegramConfig]:
    load_environment()

    team_id = os.getenv("APPLE_MUSIC_TEAM_ID")
    key_id = os.getenv("APPLE_MUSIC_KEY_ID")
    private_key_path = os.getenv("APPLE_MUSIC_PRIVATE_KEY_PATH")
    user_token = os.getenv("APPLE_MUSIC_USER_TOKEN")
    app_id = os.getenv("BANDSINTOWN_APP_ID")
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    missing = [
        name
        for name, value in [
            ("APPLE_MUSIC_TEAM_ID", team_id),
            ("APPLE_MUSIC_KEY_ID", key_id),
            ("APPLE_MUSIC_PRIVATE_KEY_PATH", private_key_path),
            ("APPLE_MUSIC_USER_TOKEN", user_token),
            ("BANDSINTOWN_APP_ID", app_id),
            ("TELEGRAM_BOT_TOKEN", bot_token),
            ("TELEGRAM_CHAT_ID", chat_id),
        ]
        if not value
    ]

    if missing:
        raise ConfigError(f"Missing environment values: {', '.join(missing)}")

    return (
        AppleMusicConfig(
            team_id=team_id or "",
            key_id=key_id or "",
            private_key_path=private_key_path or "",
            user_token=user_token or "",
        ),
        BandsintownConfig(app_id=app_id or ""),
        TelegramConfig(bot_token=bot_token or "", chat_id=chat_id or ""),
    )


def read_private_key(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise ConfigError(f"Apple Music private key not found: {path}") from exc


def base64url_encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("utf-8").rstrip("=")


def create_apple_music_token(config: AppleMusicConfig) -> str:
    header = {"alg": "ES256", "kid": config.key_id, "typ": "JWT"}
    issued_at = int(time.time())
    expiration = issued_at + 60 * 60
    payload = {"iss": config.team_id, "iat": issued_at, "exp": expiration}

    header_b64 = base64url_encode(json.dumps(header).encode("utf-8"))
    payload_b64 = base64url_encode(json.dumps(payload).encode("utf-8"))

    signing_input = f"{header_b64}.{payload_b64}".encode("utf-8")
    private_key = read_private_key(config.private_key_path)

    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import (
            decode_dss_signature,
        )
    except ImportError as exc:
        raise ConfigError(
            "cryptography package is required for Apple Music token generation"
        ) from exc

    key = serialization.load_pem_private_key(private_key.encode("utf-8"), password=None)
    signature = key.sign(signing_input, ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(signature)
    size = key.curve.key_size // 8
    signature_bytes = r.to_bytes(size, "big") + s.to_bytes(size, "big")
    signature_b64 = base64url_encode(signature_bytes)

    return f"{header_b64}.{payload_b64}.{signature_b64}"


def request_with_retry(
    url: str, headers: Dict[str, str], params: Dict[str, str]
) -> dict:
    for attempt in range(3):
        try:
            response = requests.get(
                url,
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, requests.Timeout) as exc:
            if attempt == 2:
                raise RuntimeError(f"Request failed for {url}: {exc}")
            time.sleep(2**attempt)
    return {}


def write_run_log(
    path: Path,
    total_events: int,
    new_events: int,
    library_count: int,
    artists_checked: int,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": datetime.now(CHICAGO_TZ).isoformat(),
        "library_artists": library_count,
        "artists_checked": artists_checked,
        "events_found": total_events,
        "new_events": new_events,
    }
    existing = load_state(path)
    existing[entry["timestamp"]] = entry
    save_state(path, existing)


def fetch_apple_music_library_artists(config: AppleMusicConfig) -> List[dict]:
    token = create_apple_music_token(config)
    headers = {
        "Authorization": f"Bearer {token}",
        "Music-User-Token": config.user_token,
        "User-Agent": USER_AGENT,
    }

    url = "https://api.music.apple.com/v1/me/library/artists"
    all_artists = []
    next_url = url

    while next_url:
        data = request_with_retry(next_url, headers, params={"limit": "100"})
        all_artists.extend(data.get("data", []))
        next_path = data.get("next")
        next_url = f"https://api.music.apple.com{next_path}" if next_path else None

    return all_artists


def normalize_artist(name: str) -> str:
    name = name.casefold()
    name = re.sub(r"\bfeat\.?\b", "", name)
    name = re.sub(r"\band\b", "", name)
    name = re.sub(r"[^a-z0-9\s]", "", name)
    name = re.sub(r"\s+", " ", name)
    return name.strip()


def build_artist_set(library_artists: List[dict]) -> Set[str]:
    artists = set()
    for artist in library_artists:
        name = artist.get("attributes", {}).get("name")
        if name:
            artists.add(normalize_artist(name))
    return {artist for artist in artists if artist}


def build_bandsintown_artist_query(artist: str) -> str:
    return quote(artist, safe="")


def fetch_bandsintown_events(
    config: BandsintownConfig,
    artists: Iterable[str],
    start_date: datetime,
    end_date: datetime,
) -> List[EventRecord]:
    events: List[EventRecord] = []
    headers = {"User-Agent": USER_AGENT}

    for artist in artists:
        if not artist:
            continue
        query_name = build_bandsintown_artist_query(artist)
        url = f"https://rest.bandsintown.com/artists/{query_name}/events"
        params = {
            "app_id": config.app_id,
            "date": f"{start_date.date()}:{end_date.date()}",
            "radius": str(SEARCH_RADIUS_MILES),
            "lat": str(CHICAGO_LAT),
            "lon": str(CHICAGO_LON),
        }

        try:
            response = request_with_retry(url, headers=headers, params=params)
        except RuntimeError as exc:
            print(f"Error fetching events for {artist}: {exc}")
            continue

        if isinstance(response, dict) and response.get("error"):
            print(f"Bandsintown error for {artist}: {response.get('error')}")
            continue

        if not isinstance(response, list):
            continue

        for event in response:
            event_id = str(event.get("id"))
            if not event_id:
                continue
            venue = event.get("venue", {})
            event_datetime = event.get("datetime") or ""
            event_dt = parse_event_date(event_datetime)
            if not event_dt:
                continue
            if event_dt < start_date:
                continue
            city = venue.get("city", "")
            name = event.get("artist", {}).get("name") or artist
            url = event.get("url", "")
            events.append(
                EventRecord(
                    event_id=event_id,
                    artist=name,
                    date=event_datetime,
                    venue=venue.get("name", "Unknown venue"),
                    city=city,
                    url=url,
                    source="bandsintown",
                )
            )

        time.sleep(0.3)

    return events


def parse_event_date(date_str: str) -> Optional[datetime]:
    if not date_str:
        return None
    try:
        parsed = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return parsed.astimezone(CHICAGO_TZ)
    except ValueError:
        return None


def load_state(path: Path) -> Dict[str, dict]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
            if isinstance(data, dict):
                return data
    except json.JSONDecodeError:
        pass
    return {}


def save_state(path: Path, data: Dict[str, dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, sort_keys=True)


def generate_calendar(events: List[EventRecord], path: Path) -> None:
    calendar = Calendar()
    calendar.add("prodid", "-//Apple Music Gigs Chicago//")
    calendar.add("version", "2.0")

    for event in events:
        event_dt = parse_event_date(event.date)
        if not event_dt:
            continue
        ical_event = Event()
        ical_event.add("summary", event.artist)
        ical_event.add("dtstart", event_dt)
        ical_event.add("dtend", event_dt + timedelta(hours=3))
        ical_event.add("location", f"{event.venue}, {event.city}")
        ical_event.add("url", event.url)
        ical_event.add("uid", f"{event.event_id}@bandsintown")
        calendar.add_component(ical_event)

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(calendar.to_ical())


def build_message(events: List[EventRecord]) -> str:
    if not events:
        return ""

    upcoming = sorted(events, key=lambda event: event.date)
    header = f"🎵 New Chicago Gigs ({len(upcoming)})\n"
    lines = [header, "=" * 28, ""]

    for event in upcoming:
        event_dt = parse_event_date(event.date)
        date_label = event_dt.strftime("%b %d, %Y") if event_dt else event.date
        artist = escape(event.artist)
        venue = escape(event.venue)
        lines.append(f"<b>{artist}</b>")
        lines.append(f"{date_label} · {venue}")
        if event.url:
            url = escape(event.url)
            lines.append(f'<a href="{url}">Bandsintown</a>')
        lines.append("")

    return "\n".join(lines).strip()


def diff_new_events(
    events: List[EventRecord], state: Dict[str, dict]
) -> Tuple[List[EventRecord], Dict[str, dict]]:
    new_events: List[EventRecord] = []
    updated_state = dict(state)
    now = datetime.now(CHICAGO_TZ).isoformat()

    for event in events:
        existing = updated_state.get(event.event_id)
        if existing:
            existing["last_seen"] = now
            updated_state[event.event_id] = existing
            continue

        updated_state[event.event_id] = {
            "artist": event.artist,
            "date": event.date,
            "venue": event.venue,
            "city": event.city,
            "url": event.url,
            "source": event.source,
            "first_seen": now,
            "last_seen": now,
            "notified_at": None,
        }
        new_events.append(event)

    return new_events, updated_state


def update_notified_at(
    state: Dict[str, dict], events: List[EventRecord]
) -> Dict[str, dict]:
    now = datetime.now(CHICAGO_TZ).isoformat()
    updated = dict(state)
    for event in events:
        record = updated.get(event.event_id)
        if record:
            record["notified_at"] = now
            updated[event.event_id] = record
    return updated


async def send_telegram_message(config: TelegramConfig, message: str) -> bool:
    if not message:
        return False
    try:
        bot = Bot(token=config.bot_token)
        await bot.send_message(chat_id=config.chat_id, text=message, parse_mode="HTML")
        print("Telegram message sent")
        return True
    except TelegramError as exc:
        print(f"Error sending Telegram message: {exc}")
        return False


def filter_state_events(state: Dict[str, dict]) -> List[EventRecord]:
    records = []
    for event_id, data in state.items():
        try:
            records.append(
                EventRecord(
                    event_id=event_id,
                    artist=data["artist"],
                    date=data["date"],
                    venue=data.get("venue", "Unknown venue"),
                    city=data.get("city", ""),
                    url=data.get("url", ""),
                    source=data.get("source", "bandsintown"),
                )
            )
        except KeyError:
            continue
    return records


def main() -> None:
    print(
        f"Starting Apple Music gigs check at {datetime.now(CHICAGO_TZ).strftime('%Y-%m-%d %H:%M:%S %Z')}"
    )

    try:
        apple_config, bands_config, telegram_config = load_config()
    except ConfigError as exc:
        print(f"Config error: {exc}")
        sys.exit(1)

    library_artists = fetch_apple_music_library_artists(apple_config)
    artist_set = build_artist_set(library_artists)

    if not artist_set:
        print("No artists found in Apple Music library")
        return

    start_date = datetime.now(CHICAGO_TZ)
    end_date = start_date + timedelta(days=MONTHS_AHEAD * 30)

    events = fetch_bandsintown_events(
        bands_config, sorted(artist_set), start_date, end_date
    )

    state = load_state(STATE_FILE)
    new_events, updated_state = diff_new_events(events, state)

    generate_calendar(filter_state_events(updated_state), ICAL_FILE)

    if new_events:
        message = build_message(new_events)
        sent = asyncio.run(send_telegram_message(telegram_config, message))
        if sent:
            updated_state = update_notified_at(updated_state, new_events)

    save_state(STATE_FILE, updated_state)
    write_run_log(
        RUN_LOG_FILE,
        total_events=len(events),
        new_events=len(new_events),
        library_count=len(artist_set),
        artists_checked=len(artist_set),
    )
    print(
        f"Finished run. Found {len(events)} event(s), {len(new_events)} new event(s)."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Unexpected error: {exc}", file=sys.stderr)
        sys.exit(1)
