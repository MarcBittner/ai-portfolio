#!/bin/bash
# Reads one GPU node and prints a capture for the sign-off page. It changes no setting.
# Run as root:  NODE=<kubernetes node name> LEAF_JSON=<config_db.json of the leaf> \
#               CHANGE_LOG=<your log> BENCH_DIR=<directory on the storage> bash collect.sh > capture.txt
# BENCH_DIR needs one folder per GPU (gpu0, gpu1, ...) already filled by a gdsio write test (-I 1).
# The read test runs on all GPUs together for 60 seconds and loads the storage. Leave BENCH_DIR empty to skip it.
set -u
PATH="$PATH:/usr/sbin:/usr/local/cuda/gds/tools"

show() { # show <heading> <command...>: nothing is printed when the tool is not there or says nothing
  local head=$1 out
  shift
  command -v "$1" >/dev/null 2>&1 || return 0
  out=$("$@" 2>/dev/null)
  [ -n "$out" ] && printf '##> %s\n%s\n' "$head" "$out"
  return 0
}

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

show "date -Is" date -Is
show "uptime -s" uptime -s
show "uname -r" uname -r
show "ofed_info -s" ofed_info -s
query=(--query-gpu=index,pci.bus_id,driver_version --format=csv,noheader)
show "nvidia-smi ${query[*]}" nvidia-smi "${query[@]}"

if [ -n "${BENCH_DIR:-}" ] && command -v gdsio >/dev/null 2>&1; then
  for g in $(nvidia-smi --query-gpu=index --format=csv,noheader | cut -d, -f1); do
    gdsio -D "$BENCH_DIR/gpu$g" -d "$g" -w 16 -s 16G -i 1M -x 0 -I 0 -T 60 >"$tmp/$g" 2>/dev/null &
  done
  sleep "${WARMUP:-10}" # links leave their idle speed before lspci looks at them
fi

show "rdma link" rdma link
[ -d /sys/class/infiniband ] &&
  show "rdma sysfs" grep -sHE "." /sys/class/infiniband/*/device/uevent /sys/class/infiniband/*/ports/1/{rate,state} \
    /sys/class/infiniband/*/tc/1/traffic_class /sys/class/infiniband/*/ports/1/counters/port_rcv_packets \
    /sys/class/infiniband/*/ports/1/hw_counters/{out_of_sequence,rp_cnp_handled}
show "ibv_devinfo" ibv_devinfo
if command -v rdma >/dev/null 2>&1; then
  for dev in $(rdma link | sed -n 's/.*netdev \([^ ]*\).*/\1/p'); do
    show "mlnx_qos -i $dev" mlnx_qos -i "$dev"
  done
fi
show "lsmod" lsmod
show "gdscheck -p" gdscheck -p
show "lspci -vvv" lspci -vvv
wait
for f in "$tmp"/*; do
  [ -s "$f" ] && printf '##> gdsio -D %s/gpu%s -d %s -w 16 -s 16G -i 1M -x 0 -I 0 -T 60\n%s\n' \
    "$BENCH_DIR" "${f##*/}" "${f##*/}" "$(cat "$f")"
done
[ -n "${NODE:-}" ] && show "kubelet configz" kubectl get --raw "/api/v1/nodes/$NODE/proxy/configz"
[ -f "${LEAF_JSON:-}" ] && show "switch config_db.json" cat "$LEAF_JSON"
[ -f "${CHANGE_LOG:-}" ] && show "change log" cat "$CHANGE_LOG"
exit 0
