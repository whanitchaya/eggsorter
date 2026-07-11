#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python3}"
PYTHON_VERSION="${PYTHON_VERSION:-3.14}"
REQUIREMENTS_FILE="${REQUIREMENTS_FILE:-requirements.txt}"

run_with_uv() {
  if ! command -v uv >/dev/null 2>&1; then
    echo "Python command not found: $PYTHON_BIN"
    echo "Install Python $PYTHON_VERSION or install uv to run the build."
    exit 1
  fi

  echo "Python command not usable; running build with uv and Python $PYTHON_VERSION."

  build_cmd() {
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

  mkdir -p "$ROOT_DIR/staticfiles" "$ROOT_DIR/media"

  build_cmd collectstatic --no-input
  build_cmd migrate --no-input
}

cd "$ROOT_DIR"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  run_with_uv
  exit 0
fi

if ! "$PYTHON_BIN" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >/dev/null 2>&1; then
  run_with_uv
  exit 0
fi

"$PYTHON_BIN" -m pip install --upgrade pip
"$PYTHON_BIN" -m pip install -r "$REQUIREMENTS_FILE"
mkdir -p staticfiles media
"$PYTHON_BIN" manage.py collectstatic --no-input
"$PYTHON_BIN" manage.py migrate --no-input
