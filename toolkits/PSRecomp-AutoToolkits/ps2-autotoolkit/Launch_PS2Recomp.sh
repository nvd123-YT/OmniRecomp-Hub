#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ $# -eq 0 ]]; then
  printf 'Enter the PS2 recompilation project folder: '
  IFS= read -r PROJECT_DIR
  [[ -n "$PROJECT_DIR" ]] || { echo "No project folder supplied." >&2; exit 2; }
  set -- "$PROJECT_DIR"
fi
exec "$SCRIPT_DIR/../../launch_with_runtime.sh" "$SCRIPT_DIR/tools/auto_recomp_engine.py" "$@"
