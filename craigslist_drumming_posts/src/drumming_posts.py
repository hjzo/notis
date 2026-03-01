import asyncio
import os
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Tuple, Optional

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from telegram import Bot
from telegram.error import TelegramError
import pytz

CRAIGSLIST_URL = "https://chicago.craigslist.org/search/muc"
CHICAGO_TZ = pytz.timezone("America/Chicago")
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
REPO_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SHARED_TELEGRAM_ENV_FILE = REPO_ROOT / ".env.telegram"
PROJECT_ENV_FILE = PROJECT_ROOT / ".env"


def load_environment() -> None:
    if SHARED_TELEGRAM_ENV_FILE.exists():
        load_dotenv(SHARED_TELEGRAM_ENV_FILE)

    if PROJECT_ENV_FILE.exists():
        load_dotenv(PROJECT_ENV_FILE)


def fetch_with_retry(url: str, max_retries: int = 3) -> Optional[requests.Response]:
    """Fetch URL with retries on timeout."""
    for attempt in range(max_retries):
        try:
            response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
            response.raise_for_status()
            return response
        except (requests.RequestException, requests.Timeout) as e:
            print(f"Attempt {attempt + 1}/{max_retries} failed: {e}")
            if attempt < max_retries - 1:
                time.sleep(2**attempt)  # Exponential backoff
            else:
                print(f"Failed to fetch {url} after {max_retries} attempts")
                return None


def fetch_craigslist_posts() -> List[Tuple[str, str]]:
    """Fetch all posts from Craigslist musicians page."""
    print("Fetching Craigslist musicians page...")
    response = fetch_with_retry(CRAIGSLIST_URL)
    if not response:
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    posts = []

    for result_item in soup.find_all("li", class_="cl-static-search-result"):
        link = result_item.find("a")
        if link:
            url = link.get("href", "")
            title_div = result_item.find("div", class_="title")
            title = (
                title_div.get_text(strip=True) if title_div else link.get("title", "")
            )
            if url and title:
                posts.append((url, title))

    print(f"Found {len(posts)} posts on main page")
    return posts


def is_drumming_post(title: str) -> bool:
    """Check if title contains drum-related keywords (case insensitive)."""
    return bool(re.search(r".*drum.*", title, re.IGNORECASE))


def get_post_details(url: str) -> Optional[Tuple[datetime, str, str]]:
    """Visit post page and extract timestamp, location, and title."""
    response = fetch_with_retry(url)
    if not response:
        return None

    soup = BeautifulSoup(response.text, "html.parser")

    # Extract timestamp
    time_element = soup.find("time")
    post_datetime = None
    if time_element:
        try:
            datetime_attr = time_element.get("datetime")
            if datetime_attr and isinstance(datetime_attr, str):
                # Parse ISO format datetime and convert to Chicago timezone
                post_datetime = datetime.fromisoformat(datetime_attr)
                post_datetime = post_datetime.astimezone(CHICAGO_TZ)
        except (AttributeError, ValueError, TypeError):
            pass

    if not post_datetime:
        print(f"Warning: No timestamp found for {url}")
        return None

    # Extract location
    location = "Unknown"
    location_elements = [
        soup.find("div", class_="mapaddress"),
        soup.find("p", class_="attrgroup"),
        soup.find("span", class_="posttitle"),
    ]
    for loc_elem in location_elements:
        if loc_elem and hasattr(loc_elem, "get_text"):
            location_text = loc_elem.get_text(strip=True)
            if location_text:
                location = location_text
                break

    # Extract title
    title = "Unknown"
    title_elements = [
        soup.find("h1", class_="postingtitle"),
        soup.find("h2", class_="postingtitle"),
        soup.find("title"),
    ]
    for title_elem in title_elements:
        if title_elem and hasattr(title_elem, "get_text"):
            title_text = title_elem.get_text(strip=True)
            if title_text:
                title = title_text
                break

    return (post_datetime, location, title)


def is_within_week(post_date: datetime) -> bool:
    """Check if post date is within the last 7 days."""
    now = datetime.now(CHICAGO_TZ)
    week_ago = now - timedelta(days=7)
    return post_date >= week_ago


def format_telegram_message(posts: List[Tuple[datetime, str, str, str]]) -> str:
    """Format posts into a single Telegram message."""
    if not posts:
        return "🥁 Weekly Drumming Posts\n\nNo drumming-related posts found in the last 7 days."

    # Sort by date (newest first)
    posts_sorted = sorted(posts, key=lambda x: x[0], reverse=True)

    date_str = posts_sorted[0][0].strftime("%b %d, %Y")
    message = f"🥁 Weekly Drumming Posts ({date_str})\n"
    message += "=" * 36 + "\n\n"

    for post_date, location, title, url in posts_sorted:
        date_str = post_date.strftime("%b %d")
        message += f"📍 {location}\n"
        message += f"[{date_str}] {title}\n"
        message += f"{url}\n\n"

    message += f"---\nFound {len(posts)} drum-related post(s) in the last 7 days"

    return message


async def send_telegram_message(message: str) -> bool:
    """Send message via Telegram bot."""
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not bot_token or not chat_id:
        print(
            "Error: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set in "
            "/home/geupelo/notis/.env.telegram"
        )
        return False

    try:
        bot = Bot(token=bot_token)
        await bot.send_message(chat_id=chat_id, text=message, parse_mode="HTML")
        print("Message sent successfully to Telegram")
        return True
    except TelegramError as e:
        print(f"Error sending Telegram message: {e}")
        return False


async def main():
    """Main script execution."""
    print(
        f"Starting drumming posts script at {datetime.now(CHICAGO_TZ).strftime('%Y-%m-%d %H:%M:%S %Z')}"
    )

    load_environment()

    # Fetch all posts from main page
    all_posts = fetch_craigslist_posts()
    if not all_posts:
        print("No posts found on Craigslist page")
        return

    # Filter for drumming-related posts
    print("Filtering for drumming-related posts...")
    drum_posts = [(url, title) for url, title in all_posts if is_drumming_post(title)]
    print(f"Found {len(drum_posts)} drumming-related post titles")

    if not drum_posts:
        message = "🥁 Weekly Drumming Posts\n\nNo drumming-related posts found in the last 7 days."
        await send_telegram_message(message)
        return

    # Get details for each drumming post
    print("Fetching post details...")
    recent_posts = []

    for url, _ in drum_posts:
        details = get_post_details(url)
        if details:
            post_date, location, title = details
            if is_within_week(post_date):
                recent_posts.append((post_date, location, title, url))
        time.sleep(1)  # Be respectful to Craigslist

    print(f"Found {len(recent_posts)} posts from the last 7 days")

    # Format and send message
    message = format_telegram_message(recent_posts)
    await send_telegram_message(message)

    print("Script completed")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)
