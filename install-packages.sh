#!/usr/bin/env bash
# Install Ubuntu packages on the GitHub runner without ever hanging on a stuck server.
# 26 Dec 2026: apt sat silent for 6 minutes on GitHub's package mirror and the 03:07 run failed.
# Each try has its own time limit; after the first one the slow mirror is dropped for Ubuntu's own.
# Usage: bash install-packages.sh ffmpeg [more packages]
set -u
tries=${PACKAGE_TRIES:-3}
list_seconds=${PACKAGE_LIST_SECONDS:-40}
fetch_seconds=${PACKAGE_FETCH_SECONDS:-60}
mirrors=${PACKAGE_MIRRORS:-/etc/apt/apt-mirrors.txt}
options=(-o Acquire::http::Timeout=15 -o Acquire::https::Timeout=15 -o Acquire::Retries=1 -o DPkg::Lock::Timeout=30)

# 14 Dec 2026: Microsoft's package list sometimes answers 403, and nothing from it is needed.
sudo rm -f /etc/apt/sources.list.d/microsoft*.list /etc/apt/sources.list.d/microsoft*.sources

for try in $(seq 1 "$tries"); do
  echo "packages: try $try of $tries: $*"
  sudo timeout -k 5 "$list_seconds" apt-get update -qq "${options[@]}" \
    || echo "packages: the list refresh failed or took over ${list_seconds}s; trying the download anyway"
  # Only the download can hang, so only the download is cut off. The install itself is never interrupted.
  if sudo timeout -k 5 "$fetch_seconds" apt-get install -y -qq --download-only "${options[@]}" "$@" \
    && sudo apt-get install -y -qq --no-download "${options[@]}" "$@"; then
    echo "packages: installed on try $try"
    exit 0
  fi
  echo "packages: try $try did not finish"
  if [ -f "$mirrors" ] && grep -q azure "$mirrors" && grep -qv azure "$mirrors"; then
    echo "packages: leaving GitHub's mirror for Ubuntu's own server"
    sudo sed -i '/azure/d' "$mirrors"
  fi
done
echo "packages: could not install $* after $tries tries" >&2
exit 1
