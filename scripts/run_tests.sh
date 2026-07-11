#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-$ROOT_DIR/.venv/bin/python}"
PYTHON_VERSION="${PYTHON_VERSION:-3.14}"
TEST_LABELS="${*:-eggs myapp}"

run_with_uv() {
  if ! command -v uv >/dev/null 2>&1; then
    echo "uv is not installed and the configured Python cannot run Django."
    echo "Install Python $PYTHON_VERSION and requirements.txt, or install uv."
    exit 1
  fi

  cd /tmp
  exec uv run \
    --isolated \
    --no-project \
    --python "$PYTHON_VERSION" \
    --with-requirements "$ROOT_DIR/requirements.txt" \
    python "$ROOT_DIR/manage.py" test $TEST_LABELS
}

if [ -x "$PYTHON_BIN" ] && "$PYTHON_BIN" -c "import django" >/dev/null 2>&1; then
  cd "$ROOT_DIR"
  exec "$PYTHON_BIN" manage.py test $TEST_LABELS
fi

run_with_uv
