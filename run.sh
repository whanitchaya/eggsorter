#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV_DIR="${VENV_DIR:-.venv}"
REQUIREMENTS_FILE="${REQUIREMENTS_FILE:-requirements.txt}"
RUN_COLLECTSTATIC="${RUN_COLLECTSTATIC:-0}"
SKIP_INSTALL="${SKIP_INSTALL:-0}"
SKIP_MIGRATE="${SKIP_MIGRATE:-0}"
CREATE_DEV_ADMIN="${CREATE_DEV_ADMIN:-1}"
DEV_ADMIN_USERNAME="${DEV_ADMIN_USERNAME:-admin}"
DEV_ADMIN_PASSWORD="${DEV_ADMIN_PASSWORD:-admin}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python command not found: $PYTHON_BIN"
  echo "Set PYTHON_BIN=/path/to/python and run again."
  exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
  echo "Creating virtual environment: $VENV_DIR"
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

PYTHON="$VENV_DIR/bin/python"
PIP_STAMP="$VENV_DIR/.requirements-installed"

if [ "$SKIP_INSTALL" != "1" ]; then
  if [ ! -f "$PIP_STAMP" ] || [ "$REQUIREMENTS_FILE" -nt "$PIP_STAMP" ]; then
    echo "Installing Python dependencies..."
    "$PYTHON" -m pip install --upgrade pip
    "$PYTHON" -m pip install -r "$REQUIREMENTS_FILE"
    touch "$PIP_STAMP"
  else
    echo "Dependencies already installed."
  fi
fi

mkdir -p staticfiles media

if [ "$SKIP_MIGRATE" != "1" ]; then
  echo "Applying database migrations..."
  "$PYTHON" manage.py migrate --no-input
fi

if [ "$CREATE_DEV_ADMIN" = "1" ]; then
  echo "Preparing local admin login..."
  "$PYTHON" manage.py ensure_dev_admin \
    --username "$DEV_ADMIN_USERNAME" \
    --password "$DEV_ADMIN_PASSWORD" \
    --update-existing
fi

if [ "$RUN_COLLECTSTATIC" = "1" ]; then
  echo "Collecting static files..."
  "$PYTHON" manage.py collectstatic --no-input
fi

echo "Starting Egg Sorter at http://$HOST:$PORT/"
exec "$PYTHON" manage.py runserver "$HOST:$PORT"
