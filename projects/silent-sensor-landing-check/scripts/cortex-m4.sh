#!/usr/bin/env bash
# Compiles the flight part alone for a Cortex-M4 and prints its size. A size check only: nothing runs on a board.
set -euo pipefail
cd "$(dirname "$0")/.."
read -r -a flags <<<"$(node -e "import('./scripts/flags.mjs').then(f=>console.log(f.flightDefines(200).join(' ')))")"
out=$(mktemp -d)
arm-none-eabi-g++ -mcpu=cortex-m4 -mthumb -mfloat-abi=hard -mfpu=fpv4-sp-d16 -std=c++17 -Os -ffreestanding \
  -fno-exceptions -fno-rtti -fno-threadsafe-statics -Wall -Wextra -Werror "${flags[@]}" -c cpp/flight.cpp -o "$out/flight.o"
arm-none-eabi-size "$out/flight.o"
arm-none-eabi-nm --undefined-only "$out/flight.o"
rm -r "$out"
