#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

python3 -m compileall "$ROOT_DIR/eggs" "$ROOT_DIR/eggsorter" "$ROOT_DIR/myapp" "$ROOT_DIR/manage.py"
"$ROOT_DIR/scripts/run_tests.sh" eggs myapp
