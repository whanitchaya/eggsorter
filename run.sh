#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

ROOT_DIR="$(pwd)"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8000}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
PYTHON_VERSION="${PYTHON_VERSION:-3.14}"
VENV_DIR="${VENV_DIR:-.venv}"
REQUIREMENTS_FILE="${REQUIREMENTS_FILE:-requirements.txt}"
RUN_COLLECTSTATIC="${RUN_COLLECTSTATIC:-0}"
SKIP_INSTALL="${SKIP_INSTALL:-0}"
SKIP_MIGRATE="${SKIP_MIGRATE:-0}"
CREATE_DEV_ADMIN="${CREATE_DEV_ADMIN:-1}"
DEV_ADMIN_USERNAME="${DEV_ADMIN_USERNAME:-admin}"
DEV_ADMIN_PASSWORD="${DEV_ADMIN_PASSWORD:-admin}"

run_with_uv() {
  if ! command -v uv >/dev/null 2>&1; then
    echo "The local virtual environment is not usable, and uv is not installed."
    echo "Install Python $PYTHON_VERSION and recreate .venv, or install uv."
    exit 1
  fi

  echo "Local virtual environment is not usable; running with uv and Python $PYTHON_VERSION."

  django() {
    (
      cd /tmp
      uv run \
        --isolated \
        --no-project \
        --python "$PYTHON_VERSION" \
        --with-requirements "$ROOT_DIR/$REQUIREMENTS_FILE" \
        python "$ROOT_DIR/manage.py" "$@"
    )
  }

  mkdir -p logs staticfiles media

  if [ "$SKIP_MIGRATE" != "1" ]; then
    echo "Applying database migrations..."
    django migrate --no-input
  fi

  if [ "$CREATE_DEV_ADMIN" = "1" ]; then
    echo "Preparing local admin login..."
    django ensure_dev_admin \
      --username "$DEV_ADMIN_USERNAME" \
      --password "$DEV_ADMIN_PASSWORD" \
      --update-existing
  fi

  if [ "$RUN_COLLECTSTATIC" = "1" ]; then
    echo "Collecting static files..."
    django collectstatic --no-input
  fi

  echo "Starting Egg Sorter at http://$HOST:$PORT/"
  cd /tmp
  exec uv run \
    --isolated \
    --no-project \
    --python "$PYTHON_VERSION" \
    --with-requirements "$ROOT_DIR/$REQUIREMENTS_FILE" \
    python "$ROOT_DIR/manage.py" runserver "$HOST:$PORT" --noreload
}

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python command not found: $PYTHON_BIN"
  echo "Set PYTHON_BIN=/path/to/python and run again."
  run_with_uv
fi

if [ ! -d "$VENV_DIR" ]; then
  echo "Creating virtual environment: $VENV_DIR"
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

PYTHON="$VENV_DIR/bin/python"
PIP_STAMP="$VENV_DIR/.requirements-installed"

if ! "$PYTHON" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >/dev/null 2>&1; then
  run_with_uv
fi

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
