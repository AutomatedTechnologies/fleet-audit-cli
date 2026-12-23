#!/bin/sh
PATH="/usr/bin:/bin:/usr/sbin:/sbin:${PATH:-}"
# Fleet Audit CLI 0.2.1 — find Java 17+ and run the jar.
# Java is required and NOT bundled in this app. Candidates, in order:
# $JAVA_HOME, /usr/libexec/java_home -v 17+, java on PATH, and the
# JavaDistro bundled runtime. Each candidate's major version is
# checked; an old Java is never used silently.
DIR="$(cd "$(dirname "$0")" && pwd)"
JAR="$DIR/fleet-audit.jar"

java_major() {
  # Prints the major version of "$1" (e.g. 17), or nothing.
  _v="$("$1" -version 2>&1 | head -n 1)"
  _v="$(printf '%s' "$_v" | sed -n 's/.*version "\([0-9][0-9.]*\).*/\1/p')"
  [ -z "$_v" ] && return 0
  case "$_v" in
    1.*) printf '%s' "$_v" | cut -d. -f2 ;;
    *)   printf '%s' "$_v" | cut -d. -f1 ;;
  esac
}

FOUND_OLD=""
try_java() {
  [ -n "$1" ] && [ -x "$1" ] || return 1
  _major="$(java_major "$1")"
  if [ -n "$_major" ] && [ "$_major" -ge 17 ] 2>/dev/null; then
    JAVA="$1"
    return 0
  fi
  [ -n "$_major" ] && FOUND_OLD="$1 (Java $_major)"
  return 1
}

JAVA=""
if [ -n "${JAVA_HOME:-}" ]; then
  try_java "$JAVA_HOME/bin/java" || true
fi
if [ -z "$JAVA" ] && [ -x /usr/libexec/java_home ]; then
  _home="$(/usr/libexec/java_home -v 17+ 2>/dev/null || true)"
  [ -n "$_home" ] && { try_java "$_home/bin/java" || true; }
fi
if [ -z "$JAVA" ]; then
  try_java "$(command -v java 2>/dev/null || true)" || true
fi
if [ -z "$JAVA" ]; then
  try_java "/Applications/JavaDistro.app/Contents/runtime/bin/java" || true
fi

if [ -z "$JAVA" ]; then
  echo "Fleet Audit CLI 0.2.1 needs Java 17 or newer, which is not bundled in this app." >&2
  if [ -n "$FOUND_OLD" ]; then
    echo "Found only: $FOUND_OLD" >&2
  else
    echo "No Java was found on this Mac." >&2
  fi
  echo "Install Eclipse Temurin 17.0.8.1+1 or newer (macOS 10.15+), then launch Fleet Audit CLI again." >&2
  exit 1
fi

exec "$JAVA" -jar "$JAR" "$@"
