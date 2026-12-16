#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."

CONFIG="${1:-config.toml}"
exec python -m mifeng_runner doctor --config "$CONFIG" --json
