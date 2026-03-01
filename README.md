# Notis Monorepo

## Package Manager

All subprojects use `uv` for dependency management and lockfiles.

## Shared Telegram Config

Telegram bot credentials are centralized at repo root:

```bash
cp .env.telegram.example .env.telegram
```

Set these once:

```env
TELEGRAM_BOT_TOKEN=...
TELEGRAM_CHAT_ID=...
```

All mini-projects load this shared file automatically.

## Project-Specific Config

Each mini-project can still keep its own `.env` for non-Telegram settings:

- `apple_music_gigs_chicago/.env` (Apple Music + Bandsintown keys)
- `tennis_on_the_lake_indoor/.env` (tennis monitor filters and runtime options)
- `craigslist_drumming_posts/.env` (optional, currently no required non-Telegram vars)

## Requirement

`/home/geupelo/notis/.env.telegram` is required for Telegram-connected projects.
