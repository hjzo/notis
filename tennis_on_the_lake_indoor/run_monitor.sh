#!/bin/bash
# Tennis on the Lake Monitor - Cron Runner Script
# Run this script hourly to check for available tennis classes

set -e

# Configuration
SCRIPT_DIR="/home/geupelo/notis/tennis_on_the_lake_indoor"
VENV_PATH="$SCRIPT_DIR/.venv"
PYTHON_PATH="$VENV_PATH/bin/python"
ENV_FILE="$SCRIPT_DIR/.env"
LOG_FILE="/tmp/tennis_monitor.log"

# Activate virtual environment and run the bot
cd "$SCRIPT_DIR"
source "$VENV_PATH/bin/activate"

export PYTHONPATH="$SCRIPT_DIR/src"

echo "[$(date)] Running availability check..." >> "$LOG_FILE"

"$PYTHON_PATH" -m src.bot --check --env "$ENV_FILE" 2>&1 | tee -a "$LOG_FILE"

echo "[$(date)] Check completed" >> "$LOG_FILE"
