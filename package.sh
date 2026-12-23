#!/usr/bin/env bash
# Package Fleet Audit CLI.app (identity + execution gates in tools/package.py).
set -euo pipefail
cd "$(dirname "$0")"
python3 tools/package.py
