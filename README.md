# Fleet Audit CLI 0.1.0 — first draft

Detroit Automation Academy. A read-only device-fleet inventory report
from a CSV export: enrollment, supervision, Managed Lost Mode gaps,
OS/model spread, stale check-ins. Nothing is changed; the tool only reads.

## Run

Requires Java 17 or newer (not bundled in this draft; Eclipse Temurin
17.0.8.1+1 is the rig-verified runtime, macOS 10.15+).

    ./fleet-audit                 # sample fleet (data/devices.csv)
    ./fleet-audit path/to/export.csv
    ./fleet-audit --help
    ./fleet-audit --version
    java -jar fleet-audit.jar [devices.csv]

Exit codes: 0 success, 1 unreadable/malformed input, 2 usage error.

## Input CSV

Header, exactly:

    serial,model,osVersion,enrolled,supervised,managedLostModeReady,lastCheckIn

Booleans are `true`/`false`; `lastCheckIn` is an ISO date (`2026-12-18`).
Malformed lines fail fast with the line number. Sample: `data/devices.csv`
(8 devices), also bundled in the jar as the no-argument default.

Unsigned first draft, status testing. Academy License (revocable).
Source in `src/`; rebuild with `./build.sh`, repackage with `./package.sh`.
