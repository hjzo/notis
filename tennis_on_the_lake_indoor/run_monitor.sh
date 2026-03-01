#!/bin/bash
# Tennis on the Lake Monitor - Cron Runner Script
# Run this script hourly to check for available tennis classes

set -euo pipefail

# Configuration
SCRIPT_DIR="/home/geupelo/notis/tennis_on_the_lake_indoor"
ENV_FILE="$SCRIPT_DIR/.env"
LOG_FILE="/tmp/tennis_monitor.log"
UV_BIN="/home/geupelo/.local/bin/uv"

if [ ! -x "$UV_BIN" ]; then
  UV_BIN="$(command -v uv)"
fi

cd "$SCRIPT_DIR"

echo "[$(date)] Running availability check..." >> "$LOG_FILE"

"$UV_BIN" run --locked python src/bot.py --check --env "$ENV_FILE" 2>&1 | tee -a "$LOG_FILE"

echo "[$(date)] Check completed" >> "$LOG_FILE"
