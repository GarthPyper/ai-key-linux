#!/bin/bash
# Public inputs only. Keep the downloaded packages out of Git.
set -euo pipefail
cd "$(dirname "$0")/.."
index="$PWD/linux/nvidia.sha256"
mkdir -p work/packages
cd work/packages
get() {
    local sum=$1 file=$2 url=$3
    mkdir -p "$(dirname "$file")"
    if ! echo "$sum  $file" | sha256sum -c --status 2>/dev/null; then
        curl --fail --location --proto '=https' --retry 3 -o "$file.part" "$url"
        echo "$sum  $file.part" | sha256sum -c -
        mv "$file.part" "$file"
    fi
}
while read -r digest path; do
    get "$digest" "$path" "https://repo.download.nvidia.com/jetson/t234/$path"
done < "$index"
upstream=https://raw.githubusercontent.com/gregkh/linux/v5.15.136/drivers/hwmon
while read -r digest path; do
    get "$digest" "$path" "$upstream/$path"
done < ../../linux/hwmon.sha256
