# Tennis on the Lake Availability Monitor

Monitors Tennis on the Lake (Chicago) for available tennis class slots and sends Telegram alerts when evening (5pm+) or weekend classes become available in future sessions.

## Features

- Monitors **Advanced Intermediate 3.7+ (Adult)** and **Advanced Select 4.0-4.5+ (Adult)** programs
- Alerts for **evening slots (5pm+)** on weekdays
- Alerts for **any time** on weekends
- Detects **new sessions** (Session 10+ by default) as soon as they appear
- Tracks availability changes and notifies on new openings or when spots become full

## Requirements

- Python 3.10+
- Playwright browser
- Telegram bot credentials

## Setup

1. **Install dependencies:**
   ```bash
   cd /home/geupelo/notis/tennis_on_the_lake_indoor
   uv venv
   uv pip install -r requirements.txt
   playwright install chromium
   ```

2. **Configure shared Telegram credentials (once per repo):**
   ```bash
   cd /home/geupelo/notis
   cp .env.telegram.example .env.telegram
   ```
   Set:
   ```
   TELEGRAM_BOT_TOKEN=your_bot_token
   TELEGRAM_CHAT_ID=your_chat_id
   ```

3. **Optional project filters:**
   Edit `tennis_on_the_lake_indoor/.env`:
   ```
   TENNIS_MIN_SESSION_NUMBER=10
   ```

## Running

### Single Check
```bash
source .venv/bin/activate
python src/bot.py --check
```

### Quick Status (3.7+ vs 4.0-4.5+)
```bash
uv run python src/status.py
```

This prints a concise snapshot showing:
- last check timestamp
- whether each monitored program has availability
- count of filtered available slots and sessions
- slot times grouped by session

### Continuous Monitoring (hourly)
```bash
source .venv/bin/activate
python src/bot.py
```

### Custom Interval
```bash
source .venv/bin/activate
python src/bot.py --interval 2  # Check every 2 hours
```

## Cron Setup

Add to crontab (`crontab -e`):

```bash
# Run every hour
0 * * * * cd /home/geupelo/notis/tennis_on_the_lake_indoor && source .venv/bin/activate && python src/bot.py --check >> /tmp/tennis_monitor.log 2>&1
```

Or use the runner script:

```bash
# Add to crontab
0 * * * * /home/geupelo/notis/tennis_on_the_lake_indoor/run_monitor.sh
```

## Files

- `src/bot.py` - Main bot entry point
- `src/scraper.py` - Playwright-based web scraper
- `src/notifier.py` - Telegram notification handler
- `src/state.py` - Availability state tracking
- `src/config.py` - Configuration management
- `state.json` - Persistent state file (auto-created)
- `.env` - Project-specific environment configuration
- `../.env.telegram` - Shared Telegram bot configuration

## Current Monitored Classes

### Program 4: Advanced Intermediate 3.7+ (Adult)
- Alerts on Session 10+ when available

### Program 23: Advanced Select 4.0-4.5+ (Adult)
- Alerts on Session 10+ when available
