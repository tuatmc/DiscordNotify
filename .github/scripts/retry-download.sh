#!/usr/bin/env bash
# Runs a command again if it failed while a repository was not answering, until RETRY_UNTIL (seconds since 1970).
# Other errors fail at once. Exits with 65 if the code does not compile.
set -u
# Gradle prints only the messages of exceptions, but its plugins print the names too
uncompiled='Compilation failed; see the compiler '
transient="Could not (GET|HEAD|get resource) '|Failed to download|UnknownHostException|SSLHandshakeException|HttpTimeoutException|HttpConnectTimeoutException|SocketTimeoutException|java\.net\.(Connect|Socket)Exception|Connection reset|Premature EOF|(status|response) code:? (408|429|5[0-9]{2})"
forge_gradle=${GRADLE_USER_HOME:-~/.gradle}/caches/minecraftforge
downloads='.*/\(tools\|caches/maven\|caches/minecraft_tasks\)/.*'
pause=${RETRY_PAUSE:-30}
longest_pause=300
start=$(mktemp)
log=$(mktemp)
trap 'rm -f "$start" "$log"' EXIT

# ForgeGradle takes the error page of a repository for the file. What it makes with that is broken too, often without
# an error, and then the code does not compile. So remove everything that is new. Fails if nothing is broken.
remove_broken() {
  if [ ! -d "$forge_gradle" ] || "$(dirname "$0")/check-jars.sh" "$forge_gradle" -regex "$downloads" -cnewer "$start"; then
    return 1
  fi
  find "$forge_gradle" .gradle/mavenizer ! -path '*jdk*' -type f -cnewer "$start" -delete 2> /dev/null
  return 0
}

while true; do
  touch "$start"
  "$@" 2>&1 | tee "$log"
  status=${PIPESTATUS[0]}
  if remove_broken; then
    status=75
  elif [ "$status" = 0 ]; then
    exit 0
  # The compiler can name the exceptions of a download too
  elif grep -q "$uncompiled" "$log"; then
    exit 65
  elif ! grep -qE "$transient" "$log"; then
    exit "$status"
  fi
  if (($(date +%s) + pause >= RETRY_UNTIL)); then exit "$status"; fi
  echo "::warning::A download failed, trying again in $pause seconds"
  sleep "$pause"
  pause=$((pause * 2 < longest_pause ? pause * 2 : longest_pause))
done
