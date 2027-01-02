#!/usr/bin/env bash
# Packs what the job of a module has downloaded: pack-downloads.sh <archive> <file with the paths to leave out>
# Leaves out Minecraft and what is made from it. That is too big for the caches, and Mojang always answered so far.
set -euo pipefail
shopt -s nullglob
./gradlew --stop
# The daemon still writes into its files while it stops
while pgrep -f '[G]radleDaemon' > /dev/null; do sleep 1; done

home=build/compatibility
games=$home/games
paths=(~/.gradle/caches/modules-2 "$home/tools" "$games"/*/server/{installer.jar,libraries})
# ForgeGradle and NeoForm get some files themselves, and do not check them like Gradle and the installers
unchecked=(~/.gradle/caches/minecraftforge/forgegradle/mavenizer/caches/maven*/ ~/.gradle/caches/neoformruntime/artifacts/*/)
if [ ${#unchecked[@]} -gt 0 ]; then
  "$(dirname "$0")/check-jars.sh" "${unchecked[@]}"
  paths+=("${unchecked[@]}")
fi
clients=("$home"/minecraft/versions/forge-*)
# The old ones do not say where the list of their assets is
if [ ${#clients[@]} -gt 0 ]; then paths+=("${clients[@]}" "$home/minecraft/"{libraries,assets/indexes}); fi
excluded=('*.lock' gc.properties "$games/*/libraries/net/minecraft" "$games/*-server.jar" "$games/*/minecraft-server-patched")
tar -cPf "$1" -I 'zstd -T0 --long=30' "${excluded[@]/#/--exclude=}" --no-wildcards --exclude-from="$2" "${paths[@]}"
