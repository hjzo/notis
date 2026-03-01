# Apple Music Gigs Chicago

Weekly cron-friendly script that checks your Apple Music library artists for upcoming Chicago-area gigs (Bandsintown) and sends a Telegram notification only when new events appear.

## Requirements

- Python 3.13+
- Apple Music API access (developer token + user token)
- Bandsintown app ID
- Telegram bot token + chat ID

## Setup

1. Install dependencies

```bash
python -m pip install -r <(python -m pip freeze)
```

Or use your preferred dependency manager with `pyproject.toml`.

2. Create shared Telegram config (once per repo)

```bash
cd /home/geupelo/notis
cp .env.telegram.example .env.telegram
```

3. Create project `.env`

Copy `.env.example` to `.env` and fill in the values.

```bash
cp .env.example .env
```

4. Run once to verify

```bash
python src/apple_music_gigs.py
```

## Files

- `data/events.json`: state file to avoid repeat notifications
- `data/events.ics`: calendar export for all known events
- `data/run_log.json`: run history for cron visibility

## Cron

Example weekly cron (Mondays at 9:15am Chicago time):

```cron
15 9 * * 1 /usr/bin/env bash -lc 'cd /home/geupelo/notis/apple_music_gigs_chicago && /usr/bin/env python src/apple_music_gigs.py >> /home/geupelo/notis/apple_music_gigs_chicago/data/cron.log 2>&1'
```
