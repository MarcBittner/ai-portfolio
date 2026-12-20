# Sourced by deploy-oracle.sh and move-demo.sh. DNS stays on A1; A1 caddy forwards a demo on box A/B
# to that box's demo-edge on :8088 (reachable from A1 only).
A1=${ORACLE_HOST:-163.192.37.31}
KEY=${ORACLE_KEY:-/gits/cover/docs/spec/untracked/oci_keycloak_ssh}
DOMAIN=${DEMO_DOMAIN:-demo.tanglement.ai}

box_ip() { case $1 in A1) echo "$A1" ;; A) echo 64.181.244.143 ;; B) echo 163.192.51.7 ;; *) echo "unknown box $1" >&2; return 1 ;; esac; }
# A/B are reached through A1 (their fail2ban can ban a home IP) over one reused connection each.
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=20 -o StrictHostKeyChecking=accept-new -i "$KEY"
  -o ControlMaster=auto -o "ControlPath=/tmp/aip-ssh-%C" -o ControlPersist=120)
box_ssh() {
  local box=$1 ip; ip=$(box_ip "$1") || return 1; shift
  local jump=()
  [ "$box" = A1 ] || jump=(-o "ProxyCommand=ssh -o BatchMode=yes -o ConnectTimeout=20 -i $KEY -W %h:%p ubuntu@$A1")
  ssh "${SSH_OPTS[@]}" "${jump[@]}" "ubuntu@$ip" "$@"
}

# The A1 snippet is the live record of where a demo runs, so a stale checkout still finds it.
box_of() {
  local snip
  snip=$(box_ssh A1 "cat /opt/demos/wild/$1.caddy 2>/dev/null || true") || return 1
  case $snip in *"$(box_ip A):8088"*) echo A ;; *"$(box_ip B):8088"*) echo B ;; *) echo A1 ;; esac
}

edge_route() { # <box> <project> <hostname>
  box_ssh "$1" "printf '@%s host %s\nhandle @%s {\n\treverse_proxy demo-%s:8080\n}\n' '$2' '$3' '$2' '$2' > /opt/demos/edge/demos/$2.caddy && sudo docker exec demo-edge caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1"
}

wait_edge() { # <box> <hostname>: health through the edge, asked from A1
  box_ssh A1 "for i in \$(seq 1 40); do [ \"\$(curl -s -m 10 -o /dev/null -w '%{http_code}' -H 'Host: $2' http://$(box_ip "$1"):8088/health)\" = 200 ] && exit 0; sleep 3; done; exit 1"
}

point_a1() { # <box> <project> <hostname>; restores the previous snippet if the reload is refused
  box_ssh A1 bash -s <<REMOTE
set -euo pipefail
mkdir -p /opt/demos/backups/wild
f=/opt/demos/wild/$2.caddy
b=/opt/demos/backups/wild/$2.caddy.\$(date +%s)
[ -f \$f ] && cp \$f \$b
printf '@%s host %s\nhandle @%s {\n\treverse_proxy http://%s:8088 {\n\t\theader_up Host {host}\n\t}\n}\n' '$2' '$3' '$2' '$(box_ip "$1")' > \$f
docker exec keycloak-caddy-1 caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1 || { [ -f \$b ] && cp \$b \$f; echo "A1 caddy reload failed" >&2; exit 1; }
REMOTE
}

public_ok() { # <hostname>
  local i
  for i in $(seq 1 40); do
    [ "$(curl -s -m 15 -o /dev/null -w '%{http_code}' "https://$1/health" || true)" = 200 ] && return 0
    sleep 3
  done
  return 1
}

# A/B hold no gateway of their own: the llm-gateway alias there forwards to A1's warm cache and local model.
ensure_gateway() { # <box>
  [ "$1" = A1 ] && return 0
  box_ssh "$1" "sudo docker start demo-llm-gateway >/dev/null 2>&1 || sudo docker run -d --name demo-llm-gateway --network demos --network-alias llm-gateway --restart unless-stopped --label aip.demo=1 --memory 128m caddy:2 caddy reverse-proxy --from :8080 --to https://llm-gateway.$DOMAIN --change-host-header >/dev/null"
}

box_docker() { [ "$1" = A1 ] && echo docker || echo "sudo docker"; }
ghcr_login() { gh auth token | box_ssh "$1" "$(box_docker "$1") login ghcr.io -u MarcBittner --password-stdin >/dev/null 2>&1"; }
ghcr_logout() { box_ssh "$1" "$(box_docker "$1") logout ghcr.io >/dev/null 2>&1" || true; }

record_box() { # <demo-hosts.json> <project> <box>
  ( flock 8
    python3 - "$1" "$2" "$3" <<'PY'
import json, os, sys
path, p, box = sys.argv[1:]
d = json.load(open(path)) if os.path.exists(path) else {}
if box == "A1":
    changed = p in d
    d.pop(p, None)
else:
    changed = d.get(p) != box
    if changed:
        d[p] = box
if changed:
    open(path, "w").write(json.dumps(d, indent=1) + "\n")
PY
  ) 8>/tmp/aip-demo-hosts.lock
}
