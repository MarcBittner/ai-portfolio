#!/usr/bin/env bash
# Builds the native harness with address and undefined-behavior checks: native.sh <compiler> <wait ms> <output>
set -euo pipefail
cd "$(dirname "$0")/.."
cxx=$1 wait=$2 out=$3
read -r -a flight <<<"$(node -e "import('./scripts/flags.mjs').then(f=>console.log(f.flightDefines($wait).join(' ')))")"
read -r -a bench <<<"$(node -e "import('./scripts/flags.mjs').then(f=>console.log(f.benchDefines().join(' ')))")"
"$cxx" -std=c++17 -O1 -g -fno-exceptions -fno-rtti -ffp-contract=off -Wall -Wextra -Werror \
  -fsanitize=address,undefined -fno-sanitize-recover=all \
  "${flight[@]}" "${bench[@]}" cpp/flight.cpp cpp/bench.cpp cpp/native.cpp -o "$out"
