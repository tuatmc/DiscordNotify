#!/usr/bin/env bash
# Fails if a jar or zip that find finds with the arguments is broken: check-jars.sh <directory>... [<test of find>...]
set -euo pipefail
# 1 means an empty jar
find "$@" \( -name '*.jar' -o -name '*.zip' \) -print0 |
  xargs -0 -r -n 1 -P 4 sh -c 'unzip -tqq "$0" > /dev/null 2>&1 || [ $? -eq 1 ] || { echo "Broken: $0"; exit 1; }'
