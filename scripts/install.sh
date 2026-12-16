#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.11+ was not found in PATH." >&2
  exit 1
fi

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .

echo
echo "Installed. Next:"
echo "  .venv/bin/mifeng-runner doctor --json"
echo "  .venv/bin/mifeng-runner init"
