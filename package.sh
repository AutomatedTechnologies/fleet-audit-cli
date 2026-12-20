#!/usr/bin/env bash
# Package Fleet Audit CLI 0.1.0 for Distro: runnable jar + launcher +
# README + sample data + source, one zip. Fails closed via build.sh tests.
set -euo pipefail
cd "$(dirname "$0")"
VERSION="0.1.0"
NAME="Fleet-Audit-CLI-$VERSION"

if ! command -v javac >/dev/null && [ -x "$HOME/workspace/tools/jdk-21.0.13.1+2/bin/javac" ]; then
  export PATH="$HOME/workspace/tools/jdk-21.0.13.1+2/bin:$PATH"
fi

./build.sh --version >/dev/null
mkdir -p dist
printf 'Main-Class: academy.fleet.Main\nImplementation-Title: Fleet Audit CLI\nImplementation-Version: %s\n' "$VERSION" > dist/manifest.mf
# Jar carries production classes + bundled sample fleet only (no test class).
mkdir -p dist/jar-classes/academy/fleet
cp out/academy/fleet/AuditReport.class out/academy/fleet/CsvDeviceLoader.class \
   out/academy/fleet/Device.class out/academy/fleet/FleetAuditor.class \
   out/academy/fleet/Main.class dist/jar-classes/academy/fleet/
cp data/devices.csv dist/jar-classes/devices.csv
jar cfm "dist/fleet-audit.jar" dist/manifest.mf -C dist/jar-classes .
echo "jar OK: $(wc -c < dist/fleet-audit.jar) bytes"

rm -rf "dist/$NAME"
mkdir -p "dist/$NAME/data" "dist/$NAME/src"
cp dist/fleet-audit.jar "dist/$NAME/"
cp data/devices.csv "dist/$NAME/data/"
cp -R src/main src/test "dist/$NAME/src/"
cp build.sh package.sh "dist/$NAME/"
cat > "dist/$NAME/fleet-audit" <<'LAUNCHER'
#!/bin/sh
DIR="$(cd "$(dirname "$0")" && pwd)"
JAVA=""
if [ -n "${JAVA_HOME:-}" ] && [ -x "$JAVA_HOME/bin/java" ]; then
  JAVA="$JAVA_HOME/bin/java"
elif [ -x /usr/libexec/java_home ]; then
  HOME17="$(/usr/libexec/java_home -v 17+ 2>/dev/null || true)"
  [ -n "$HOME17" ] && [ -x "$HOME17/bin/java" ] && JAVA="$HOME17/bin/java"
fi
[ -z "$JAVA" ] && JAVA="$(command -v java || true)"
if [ -z "$JAVA" ]; then
  echo "fleet-audit: Java 17 or newer is required (not bundled in this draft)." >&2
  echo "Install Eclipse Temurin 17.0.8.1+1 or newer, then run again." >&2
  exit 1
fi
exec "$JAVA" -jar "$DIR/fleet-audit.jar" "$@"
LAUNCHER
chmod +x "dist/$NAME/fleet-audit"
cat > "dist/$NAME/README.md" <<'README'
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
README
rm -f "dist/$NAME.zip"
(cd dist && zip -qr "$NAME.zip" "$NAME")
rm -rf "dist/$NAME" dist/jar-classes dist/manifest.mf
echo "zip OK: dist/$NAME.zip $(wc -c < "dist/$NAME.zip") bytes"
shasum -a 256 "dist/$NAME.zip" dist/fleet-audit.jar 2>/dev/null || sha256sum "dist/$NAME.zip" dist/fleet-audit.jar
