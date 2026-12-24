#!/bin/sh
# Prints what one RHEL-family host really has and really runs. Reads only. Run as root:
#   ssh root@host sh -s < collect.sh >> evidence.txt
# For a golden image, run it in the image and set IMAGE=1, so the build machine's kernel is not recorded.
export LC_ALL=C
echo "### host ${HOST_NAME:-$(uname -n | cut -d. -f1)}"
echo "### collected"
date +%Y-%m-%dT%H:%M:%S
if [ -z "$IMAGE" ]; then
  echo "### uname -r"
  uname -r
fi
echo "### rpm -qa"
rpm -qa --qf '%{NAME} %{EPOCHNUM}:%{VERSION}-%{RELEASE}.%{ARCH}\n' | sort
echo "### boot free MB"
df -Pm /boot 2>/dev/null | awk 'NR==2 {print $4}'
echo "### stale libraries"
# A library replaced on disk stays mapped as "(deleted)" until its process restarts.
for m in /proc/[0-9]*/maps; do
  p=${m%/maps}
  libs=$(grep -E '\.so[^ ]* \(deleted\)$' "$m" 2>/dev/null | awk '{print $6}' | sort -u)
  [ -z "$libs" ] && continue
  unit=$(grep -oE '[^/]+\.service' "$p/cgroup" 2>/dev/null | tail -1)
  [ -z "$unit" ] && unit="process:$(cat "$p/comm" 2>/dev/null)"
  for l in $libs; do
    pkg=$(rpm -qf --qf '%{NAME}\n' "$l" 2>/dev/null | head -1)
    case "$pkg" in "" | *" "*)
      # The update changed the file name (libssl.so.3.0.7): ask who owns the library of that name now.
      pkg=$(rpm -qf --qf '%{NAME}\n' "${l%%.so*}".so.* 2>/dev/null | grep -v ' ' | head -1)
      [ -z "$pkg" ] && pkg="?$l" ;;
    esac
    echo "$unit|$pkg"
  done
done | sort -u
echo "### secure boot"
mokutil --sb-state 2>/dev/null | head -1
if command -v dkms >/dev/null 2>&1; then
  echo "### dkms status"
  dkms status 2>/dev/null
fi
if command -v nvidia-smi >/dev/null 2>&1; then
  echo "### nvidia-smi"
  nvidia-smi --query-gpu=driver_version --format=csv,noheader 2>&1 | sort -u
  echo "### module errors"
  journalctl -b --no-pager -q 2>/dev/null | grep -iE 'module.*(rejected|unavailable key)|nvidia.*(rejected|disagrees about version)' | tail -5
fi
echo "### end"
