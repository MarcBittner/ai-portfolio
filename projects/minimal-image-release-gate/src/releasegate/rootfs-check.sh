#!/usr/bin/env bash
# Usage: rootfs-check.sh <rootfs-dir> <uid> <service-command> [port]
# One line per check: PASS|FAIL <id> <detail>. Exit 1 if any check fails.
set -euo pipefail

root=$1 uid=$2 command=$3 port=${4:-}
failed=0

report() { # report <id> <offending text, empty when fine> <text when fine>
  if [ -n "$2" ]; then
    echo "FAIL $1 $2"
    failed=1
  else
    echo "PASS $1 $3"
  fi
}

listed() { (cd "$root" && find . "$@" | sed 's|^\./|/|' | sort | paste -sd' ' -); }

report no-shell "$(listed -type f \( -name sh -o -name bash -o -name dash \) -path '*bin/*')" "no shell in the image"
report no-package-manager "$(listed -type f \( -name apt -o -name apt-get -o -name dpkg \) -path '*bin/*')" \
  "no package manager in the image"
report no-setuid "$(listed -type f -perm /6000)" "no setuid or setgid files"
report no-world-writable "$(listed -type f -perm -0002)" "no world-writable files"

root_user=""
if [ "$uid" = 0 ]; then root_user="runs as uid 0, so a pod with runAsNonRoot is refused"; fi
report non-root "$root_user" "runs as numeric uid $uid, accepted by runAsNonRoot"

low_port=""
if [ -n "$port" ] && [ "$port" -lt 1024 ]; then low_port="port $port needs a privilege a restricted pod drops"; fi
report unprivileged-port "$low_port" "listens on no privileged port"

missing=""
# Mode bits, not test -x: on a noexec scratch mount -x is false for every file.
if [ -z "$(find "$root$command" -maxdepth 0 -type f -perm -0100 2>/dev/null)" ]; then missing="$command is missing or not executable"; fi
report entrypoint "$missing" "$command exists and is executable"

exit "$failed"
