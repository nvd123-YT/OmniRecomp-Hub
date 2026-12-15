#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec "$SCRIPT_DIR/../launch_with_runtime.sh" "$SCRIPT_DIR/dos-win9x-recomp/win9x_dos_autotoolkit.py" "$@"
