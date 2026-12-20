#!/usr/bin/env bash
# Build, test, and run the Fleet Audit CLI with a bare JDK (17+).
# Fails closed: any compile error or test failure exits non-zero.
set -euo pipefail
cd "$(dirname "$0")"

if ! command -v javac >/dev/null && [ -x "$HOME/workspace/tools/jdk-21.0.13.1+2/bin/javac" ]; then
  export PATH="$HOME/workspace/tools/jdk-21.0.13.1+2/bin:$PATH"
fi
command -v javac >/dev/null || { echo "javac not found — install a JDK 17+ (e.g. brew install openjdk@21)"; exit 1; }

rm -rf out
mkdir -p out
find src -name '*.java' > out/sources.txt
javac -encoding UTF-8 --release 17 -d out @out/sources.txt
cp data/devices.csv out/devices.csv
echo "compile: OK"

java -cp out academy.fleet.FleetAuditorTest
echo "tests: OK"

if [ "$#" -gt 0 ]; then
  java -cp out academy.fleet.Main "$@"
else
  java -cp out academy.fleet.Main
fi
