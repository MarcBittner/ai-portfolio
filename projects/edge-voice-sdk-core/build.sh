#!/usr/bin/env bash
# Build the libraries, the frozen 1.0 client and the deliberately broken variant into build/.
set -euo pipefail
cd "$(dirname "$0")"
out=${1:-build}
mkdir -p "$out/broken"
CXX=${CXX:-g++}
CC=${CC:-gcc}
flags=(-std=c++17 -O2 -fPIC -Wall -Wextra -Werror -Iinclude "-ffile-prefix-map=$PWD=.")
link=(-shared -Wl,--version-script=src/core/exports.map -Wl,-soname,libevsdk.so.1)
$CXX "${flags[@]}" "${link[@]}" src/core/session.cpp -o "$out/libevsdk.so.1"
ln -sf libevsdk.so.1 "$out/libevsdk.so"
$CXX "${flags[@]}" -DEVSDK_BREAK_ABI "${link[@]}" src/core/session.cpp -o "$out/broken/libevsdk.so.1"
$CXX "${flags[@]}" -shared src/core/trust.cpp -o "$out/libevsdk_trust.so" -lcrypto
$CC -std=c11 -O2 -Wall -Iabi/1.0 abi/1.0/client.c -o "$out/client-1.0" -L"$out" -levsdk
