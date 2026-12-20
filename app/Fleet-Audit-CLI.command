#!/bin/sh
PATH="/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"
# Fleet Audit CLI 0.2.0 — GUI launch lands here via Terminal.
# Runs the bundled sample fleet report, then waits so the report
# stays readable. For your own CSV, run in Terminal:
#   "/Applications/Fleet Audit CLI.app/Contents/MacOS/Fleet Audit CLI" path/to/export.csv
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "Fleet Audit CLI 0.2.0 — sample fleet report"
echo
"$DIR/run-cli.sh" "$DIR/devices.csv"
_status=$?
echo
if [ "$_status" -ne 0 ]; then
  echo "Fleet Audit CLI exited with status $_status."
fi
printf "Press Return to close this window. "
IFS= read -r _fac_x || true
exit "$_status"
