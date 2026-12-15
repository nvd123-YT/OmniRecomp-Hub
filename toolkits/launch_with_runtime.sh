#!/usr/bin/env bash
# Run a toolkit script with OmniRecomp's bundled Python when the app runtime
# is present; retain a system-Python fallback for source checkouts.
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: launch_with_runtime.sh path/to/toolkit.py [arguments...]" >&2
  exit 2
fi

SCRIPT="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
shift
SCRIPT_DIR="$(dirname "$SCRIPT")"
CURRENT="$SCRIPT_DIR"
RUNTIME=""

while :; do
  APP_RUNTIME="$CURRENT/OmniRecomp.app/Contents/Resources/OmniRecompRuntime/OmniRecompRuntime"
  if [[ -x "$APP_RUNTIME" ]]; then
    RUNTIME="$APP_RUNTIME"
    break
  fi

  if [[ "$(basename "$CURRENT")" == "OmniRecompRuntime" && -x "$CURRENT/OmniRecompRuntime" ]]; then
    RUNTIME="$CURRENT/OmniRecompRuntime"
    break
  fi

  [[ "$CURRENT" == "/" ]] && break
  CURRENT="$(dirname "$CURRENT")"
done

if [[ -n "$RUNTIME" ]]; then
  exec "$RUNTIME" "$SCRIPT" "$@"
fi

PYTHON="${OMNIRECOMP_PYTHON:-}"
if [[ -z "$PYTHON" ]]; then
  PYTHON="$(command -v python3 || true)"
fi
if [[ -z "$PYTHON" ]]; then
  echo "Python 3 was not found. Launch the bundled OmniRecomp.app or install Python 3." >&2
  exit 127
fi

exec "$PYTHON" "$SCRIPT" "$@"
