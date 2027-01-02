#!/bin/sh
# Puts the pinned Open Policy Agent static binary into the folder given, after testing its checksum.
set -eu
version=1.23.3
case "$(uname -m)" in
  x86_64 | amd64) arch=amd64 sum=eb9f15fa31dcef64b0becae753dbd3e27ec6fe7641748614d4ea7903af50bd1c ;;
  aarch64 | arm64) arch=arm64 sum=74ebcc877967025eefbf609436ae620470ddb6a504547d577b717c5610fc85c5 ;;
  *) echo "no opa build for $(uname -m)" >&2; exit 1 ;;
esac
mkdir -p "$1"
python3 -c 'import sys, urllib.request; urllib.request.urlretrieve(sys.argv[1], sys.argv[2])' \
  "https://github.com/open-policy-agent/opa/releases/download/v$version/opa_linux_${arch}_static" "$1/opa"
echo "$sum  $1/opa" | sha256sum -c - >/dev/null
chmod +x "$1/opa"
