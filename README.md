# Fleet Audit CLI 0.2.1

Detroit Automation Academy. A read-only device-fleet inventory report
from a CSV export: enrollment, supervision, Managed Lost Mode gaps,
OS/model spread, stale check-ins. Nothing is changed; the tool only reads.

0.2.1 is a real macOS app bundle, `Fleet Audit CLI.app`. It is a
command-line tool, so launching the app opens Terminal and runs the
report there: with no argument it audits the bundled sample fleet
(8 devices).

## Java requirement — read this

Requires Java 17 or newer, **not bundled** in this app (Eclipse
Temurin 17.0.8.1+1 is the rig-verified runtime, macOS 10.15+). The
app looks for Java in `$JAVA_HOME`, via `/usr/libexec/java_home`,
on the PATH, and in JavaDistro's bundled runtime, checks the major
version is 17+, and prints a plain error in Terminal if none is
found. Bundling a runtime would add about 30 MB compressed to a
tool whose download is otherwise well under 1 MB.

## Run

Launch `Fleet Audit CLI.app` (sample report in Terminal), or from a
terminal:

    "/Applications/Fleet Audit CLI.app/Contents/MacOS/Fleet Audit CLI" path/to/export.csv
    "/Applications/Fleet Audit CLI.app/Contents/MacOS/Fleet Audit CLI" --help
    "/Applications/Fleet Audit CLI.app/Contents/MacOS/Fleet Audit CLI" --version

Exit codes: 0 success, 1 unreadable/malformed input or no Java 17+,
2 usage error.

## Input CSV

Header, exactly:

    serial,model,osVersion,enrolled,supervised,managedLostModeReady,lastCheckIn

Booleans are `true`/`false`; `lastCheckIn` is an ISO date
(`2026-12-18`). Malformed lines fail fast with the line number.
Sample: `data/devices.csv` (8 devices), also bundled in the jar
and in the app's Resources as the no-argument default.

Unsigned (ad-hoc signed launcher), status testing. Academy License
(revocable). Source in `src/`; rebuild with `./build-0.2.1.sh`.
