#!/usr/bin/env bash
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
open "$APP_DIR/OmniRecomp.app" --args "$@"
