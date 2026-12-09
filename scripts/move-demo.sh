#!/usr/bin/env bash
# Usage: scripts/move-demo.sh <project> <A|B>
# Moves a running demo from A1 to box A or B with the same image and docker flags; its URL does not change.
set -euo pipefail
P=${1:?usage: move-demo.sh <project> <A|B>}
BOX=${2:?usage: move-demo.sh <project> <A|B>}
case $BOX in A|B) ;; *) echo "box must be A or B"; exit 2 ;; esac
case $P in llm-gateway|vigil) echo "$P stays on A1"; exit 2 ;; esac
ROOT=$(git rev-parse --show-toplevel)
. "$ROOT/scripts/demo-box.sh"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT

box_ssh A1 "docker inspect demo-$P && { x=\$(docker image inspect \$(docker inspect -f '{{.Image}}' demo-$P) 2>/dev/null) || x=\$(docker image inspect \$(docker inspect -f '{{.Config.Image}}' demo-$P)); } && echo \"\$x\" && echo '[\"'\$(sed -n 's/^@[^ ]* host \([^ ]*\).*/\1/p' /opt/demos/wild/$P.caddy)'\"]'" > "$TMP/inspect"
python3 - "$P" "$TMP" <<'PY'
import json, shlex, sys
p, tmp = sys.argv[1:]
dec, s, docs, i = json.JSONDecoder(), open(f"{tmp}/inspect").read(), [], 0
while s[i:].strip():
    i += len(s[i:]) - len(s[i:].lstrip())
    d, i = dec.raw_decode(s, i)
    docs.append(d[0])
c, img, host = docs
h = c["HostConfig"]
if any(m["Type"] != "volume" for m in c["Mounts"]):
    sys.exit("non-volume mount: move by hand")
a = ["--network", "demos", "--network-alias", p, "--restart", h["RestartPolicy"]["Name"], "--label", "aip.demo=1",
     "--memory", str(h["Memory"]), "--memory-swap", str(h["MemorySwap"]), "--cpus", str(h["NanoCpus"] / 1e9),
     "--pids-limit", str(h["PidsLimit"])]
if h["ReadonlyRootfs"]:
    a.append("--read-only")
for k, v in (h.get("Tmpfs") or {}).items():
    a += ["--tmpfs", f"{k}:{v}" if v else k]
for cap in h.get("CapDrop") or []:
    a += ["--cap-drop", cap]
for o in h.get("SecurityOpt") or []:
    a += ["--security-opt", o]
for m in c["Mounts"]:
    a += ["-v", f"{m['Name']}:{m['Destination']}"]
base = set(img["Config"]["Env"] or [])
open(f"{tmp}/env", "w").write("".join(e + "\n" for e in c["Config"]["Env"] if e not in base))
open(f"{tmp}/vars", "w").write(
    f"IMG={shlex.quote(c['Config']['Image'])}\nHOSTFQ={shlex.quote(host)}\nARGS={shlex.quote(shlex.join(a))}\n"
    f"VOLS={shlex.quote(' '.join(m['Name'] for m in c['Mounts']))}\n")
PY
. "$TMP/vars"
[ -n "$HOSTFQ" ] || { echo "no hostname in A1 snippet for $P"; exit 1; }

box_ssh A1 "cat /opt/demos/env/$P.env 2>/dev/null || true" | box_ssh "$BOX" "umask 077; cat > /opt/demos/env/$P.env"
box_ssh "$BOX" "umask 077; cat > /opt/demos/env/$P.run.env" < "$TMP/env"
ensure_gateway "$BOX"
ghcr_login "$BOX"
box_ssh "$BOX" "sudo docker pull -q $IMG >/dev/null"
ghcr_logout "$BOX"
for v in $VOLS; do
  box_ssh A1 "docker run --rm -v $v:/v:ro caddy:2 tar -C /v -cf - ." | box_ssh "$BOX" "sudo docker run --rm -i -v $v:/v caddy:2 tar -C /v -xpf -"
done
box_ssh "$BOX" "sudo docker rm -f demo-$P >/dev/null 2>&1; sudo docker run -d --name demo-$P $ARGS --env-file /opt/demos/env/$P.run.env $IMG >/dev/null"
edge_route "$BOX" "$P" "$HOSTFQ"
wait_edge "$BOX" "$HOSTFQ" || { echo "FAIL $P: no health on $BOX; A1 unchanged"; box_ssh "$BOX" "sudo docker logs --tail 20 demo-$P; sudo docker rm -f demo-$P >/dev/null"; exit 1; }
point_a1 "$BOX" "$P" "$HOSTFQ"
if ! public_ok "$HOSTFQ"; then
  box_ssh A1 "printf '@%s host %s\nhandle @%s {\n\treverse_proxy demo-%s:8080\n}\n' '$P' '$HOSTFQ' '$P' '$P' > /opt/demos/wild/$P.caddy && docker exec keycloak-caddy-1 caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1"
  echo "FAIL $P: public health after forwarding; A1 restored"; exit 1
fi
box_ssh A1 "docker rm -f demo-$P >/dev/null"
record_box "$ROOT/scripts/demo-hosts.json" "$P" "$BOX"
echo "MOVED $P -> $BOX https://$HOSTFQ/health 200"
