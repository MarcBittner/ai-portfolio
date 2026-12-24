#!/bin/sh
# build.sh OUT: compiles every program with the runtime checks that stop it on data that is not numeric.
set -e
cd "$(dirname "$0")"
out=$1
mkdir -p "$out/released" "$out/changed" "$out/utility"
for source in released/*.cbl changed/*.cbl utility/*.cbl; do
  cobc -x -std=ibm -debug -Wall -Wno-arithmetic-osvs -I copybooks -o "$out/${source%.cbl}" "$source"
done
