#!/usr/bin/env sh
# Convenience wrapper so `./research.sh start` behaves like `uv run research start`.
set -eu
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$SCRIPT_DIR"
exec uv run research "$@"
