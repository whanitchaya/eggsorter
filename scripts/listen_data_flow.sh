#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-$ROOT_DIR/.venv/bin/python}"
PYTHON_VERSION="${PYTHON_VERSION:-3.14}"
SOURCE_URL="${SOURCE_URL:-http://192.168.1.162/get-sd-data}"
OUTPUT="${OUTPUT:-data_flow.log}"
INTERVAL="${INTERVAL:-2}"
TIMEOUT="${TIMEOUT:-5}"

COMMAND_ARGS=(
  --url "$SOURCE_URL"
  --output "$OUTPUT"
  --interval "$INTERVAL"
  --timeout "$TIMEOUT"
)

if [ -x "$PYTHON_BIN" ] && "$PYTHON_BIN" -c "import django" >/dev/null 2>&1; then
  cd "$ROOT_DIR"
  exec "$PYTHON_BIN" manage.py listen_data_flow "${COMMAND_ARGS[@]}" "$@"
fi

if ! command -v uv >/dev/null 2>&1; then
  echo "The local virtual environment is not usable, and uv is not installed."
  echo "Install Python $PYTHON_VERSION and requirements.txt, or install uv."
  exit 1
fi

cd /tmp
exec uv run \
  --isolated \
  --no-project \
  --python "$PYTHON_VERSION" \
  --with-requirements "$ROOT_DIR/requirements.txt" \
  python "$ROOT_DIR/manage.py" listen_data_flow "${COMMAND_ARGS[@]}" "$@"
