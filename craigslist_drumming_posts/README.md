# Craigslist Drumming Posts Telegram Bot

Weekly Telegram notifications for drumming-related posts on Chicago Craigslist musicians section.

## Overview

This script scrapes the Chicago Craigslist musicians section (`chicago.craigslist.org/search/muc`), filters for drumming-related posts using regex, and sends a weekly summary via Telegram bot named "Animal" every Saturday at 9:00 AM Chicago time.

## Prerequisites

- Python 3.13 or higher
- uv package manager
- Telegram account
- Linux system (for cron scheduling)

## Installation

### 1. Install uv Package Manager

If you don't have uv installed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Or follow the official installation guide: https://github.com/astral-sh/uv

### 2. Clone or Create Project Directory

```bash
cd /path/to/your/workspace
mkdir -p craigslist_drumming_posts/src
cd craigslist_drumming_posts
```

### 3. Initialize Project and Install Dependencies

```bash
# Copy pyproject.toml and script
# (Assuming files are already in place)

# Install dependencies using uv
uv sync
```

### 4. Create Environment Configuration

```bash
# Telegram credentials are shared at repo root
cd /home/geupelo/notis
cp .env.telegram.example .env.telegram
```

## Telegram Bot Setup

### Step 1: Create Your Bot

1. Open Telegram and search for `@BotFather`
2. Send the `/newbot` command
3. Follow the prompts:
   - Choose a name for your bot: `Animal` (as requested)
   - Choose a username: e.g., `AnimalDrumBot` (must end in "bot")
4. BotFather will give you a bot token that looks like:
   ```
   1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ
   ```
5. Copy this token - you'll need it for `/home/geupelo/notis/.env.telegram`

### Step 2: Get Your Chat ID

1. Open Telegram and search for `@userinfobot`
2. Start a chat by sending any message (e.g., "hello")
3. The bot will reply with your user information including your ID
4. Copy the numeric ID - this is your chat ID

Alternatively, you can use the Telegram API directly:

1. Open a web browser and visit:
   ```
   https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getUpdates
   ```
2. Send a message to your new bot in Telegram
3. Refresh the browser page
4. Look for `{"id": 123456789, ...}` in the JSON response
5. The number in the `id` field is your chat ID

### Step 3: Configure Your Bot

Edit `/home/geupelo/notis/.env.telegram`:

```env
TELEGRAM_BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ
TELEGRAM_CHAT_ID=123456789
```

Replace with your actual bot token and chat ID.

### Step 4: Test Your Bot

Before setting up cron, test that everything works:

```bash
# Run the script manually
uv run python src/drumming_posts.py
```

You should see output like:
```
Starting drumming posts script at 2026-01-05 13:58:30 CST
Fetching Craigslist musicians page...
Found 120 posts on main page
Filtering for drumming-related posts...
Found 15 drumming-related post titles
Fetching post details...
Found 3 posts from last 7 days
Message sent successfully to Telegram
Script completed
```

Check your Telegram - you should receive a message from "Animal" bot with the drumming posts.

## Cron Setup (Automatic Scheduling)

### Option 1: Using System Timezone (America/Chicago)

If your system timezone is already set to America/Chicago:

```bash
# Open crontab
crontab -e

# Add this line (run every Saturday at 9:00 AM):
0 9 * * 6 cd /home/geupelo/notis/craigslist_drumming_posts && /home/geupelo/.local/bin/uv run python src/drumming_posts.py >> /tmp/drumming_posts.log 2>&1
```

### Option 2: Using CRON_TZ Variable

If your system timezone is different, specify Chicago timezone:

```bash
# Open crontab
crontab -e

# Add this line (specify timezone for this cron job):
CRON_TZ=America/Chicago
0 9 * * 6 cd /home/geupelo/notis/craigslist_drumming_posts && /home/geupelo/.local/bin/uv run python src/drumming_posts.py >> /tmp/drumming_posts.log 2>&1
```

### Verify System Timezone

To check your current system timezone:
```bash
timedatectl
# or
date
```

To set system timezone to America/Chicago (if needed):
```bash
sudo timedatectl set-timezone America/Chicago
```

## Message Format

You'll receive weekly Telegram messages like:

```
🥁 Weekly Drumming Posts (Jan 5, 2026)
======================================

📍 Logan Square
[Jan 5] Drummer Looking
https://chicago.craigslist.org/wcl/muc/d/wheaton-drummer-looking/7906668136.html

📍 Joliet, IL
[Jan 4] Professional Drummer ISO cover band...
https://chicago.craigslist.org/nwc/muc/d/joliet-professional-drummer-iso-cover/7901708789.html

📍 Palatine
[Jan 3] Drummer Looking to Form a Group...
https://chicago.craigslist.org/nwc/muc/d/palatine-drummer-looking-to-form-group/7906594239.html

---
Found 3 drum-related post(s) in the last 7 days
```

## How It Works

1. **Fetch Main Page**: Scrapes the Craigslist musicians section
2. **Filter Posts**: Uses regex `.*drum.*` (case insensitive) to find drum-related posts
3. **Extract Details**: Visits each post page to get:
   - Exact posting date (for 7-day filtering)
   - Location (e.g., "Logan Square", "Joliet, IL")
   - Full title
4. **Filter by Date**: Only includes posts from the last 7 days
5. **Format Message**: Creates a clean Telegram message with emojis
6. **Send Notification**: Sends via "Animal" Telegram bot
7. **Schedule**: Runs automatically every Saturday at 9:00 AM Chicago time

## Troubleshooting

### No Telegram Message Received

1. Check `/home/geupelo/notis/.env.telegram` has correct bot token and chat ID
2. Ensure bot is still active (check with BotFather)
3. Verify your Telegram account can receive messages from bots
4. Check the log file: `cat /tmp/drumming_posts.log`

### Script Fails to Run

Check the error log:
```bash
tail -f /tmp/drumming_posts.log
```

Common issues:
- **Dependencies not installed**: Run `uv sync`
- **Python version too old**: Ensure Python 3.13+
- **Network issues**: Check internet connection
- **Craigslist blocking**: The script uses user-agent headers to avoid blocks

### Cron Job Not Running

Verify cron is installed and running:
```bash
# Check if cron service is active
sudo systemctl status cron

# List your cron jobs
crontab -l

# Check cron logs (if available)
sudo grep CRON /var/log/syslog
```

### Incorrect Time

Check the script is running at the right time:
```bash
# Test run to verify timezone handling
uv run python src/drumming_posts.py | head -1

# Verify system timezone
timedatectl
```

### Too Few Posts

The script only shows posts from the last 7 days. To see all drumming posts temporarily, you can modify the `is_within_week()` function in `src/drumming_posts.py`:

```python
def is_within_week(post_date: datetime) -> bool:
    # Change timedelta(days=7) to timedelta(days=30) for 30 days
    now = datetime.now(CHICAGO_TZ)
    month_ago = now - timedelta(days=30)
    return post_date >= month_ago
```

## Manual Testing

To test the script manually at any time:

```bash
cd /home/geupelo/notis/craigslist_drumming_posts
uv run python src/drumming_posts.py
```

## Uninstallation

To remove the script and cron job:

```bash
# Remove cron job
crontab -e
# Delete the line with drumming_posts.py

# Remove project directory
rm -rf /home/geupelo/notis/craigslist_drumming_posts
```

## Project Structure

```
craigslist_drumming_posts/
├── pyproject.toml              # uv dependencies
├── src/
│   └── drumming_posts.py       # Main script
├── .env.example                # Optional project-specific config
└── README.md                   # This file
```

## Dependencies

- `requests` - HTTP requests
- `beautifulsoup4` - HTML parsing
- `python-dotenv` - Environment variables
- `python-telegram-bot` - Telegram Bot API
- `pytz` - Timezone handling

## Privacy & Terms

- This script is for personal use only
- Be respectful of Craigslist's terms of service
- The script includes rate limiting (1 second delay between requests)
- Only publicly available information is collected
- No user data is stored or transmitted

## Support

For issues or questions:
1. Check the troubleshooting section above
2. Review the log file at `/tmp/drumming_posts.log`
3. Verify your Telegram bot is still active

---

**Happy drumming! 🥁**
