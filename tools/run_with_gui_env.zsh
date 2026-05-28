#!/usr/bin/env zsh
set -euo pipefail

ROOT="${0:A:h:h}"
exec python3 "$ROOT/tools/run_with_gui_env.py" "$@"
