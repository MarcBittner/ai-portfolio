#!/bin/sh
# get-helm.sh <dir>: the pinned helm binary for this machine's architecture, checksum verified.
set -eu
v=v3.16.4
case "$(uname -m)" in x86_64) a=amd64 ;; aarch64 | arm64) a=arm64 ;; *) echo "unsupported: $(uname -m)" >&2; exit 1 ;; esac
t=$(mktemp -d)
f="helm-$v-linux-$a.tar.gz"
python3 - "$t" "$f" <<'PY'
import hashlib, sys, urllib.request
tmp, name = sys.argv[1], sys.argv[2]
data = urllib.request.urlopen(f"https://get.helm.sh/{name}", timeout=60).read()
want = urllib.request.urlopen(f"https://get.helm.sh/{name}.sha256sum", timeout=60).read().split()[0].decode()
assert hashlib.sha256(data).hexdigest() == want, "checksum mismatch"
open(f"{tmp}/{name}", "wb").write(data)
PY
mkdir -p "$1"
tar -xzf "$t/$f" -C "$t"
cp "$t/linux-$a/helm" "$1/helm"
rm -rf "$t"
