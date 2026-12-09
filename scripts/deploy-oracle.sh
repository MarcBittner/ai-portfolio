#!/usr/bin/env bash
# Usage: [ORACLE_TARGET=A1|A|B] scripts/deploy-oracle.sh <project> [--no-build]  (default: the box it runs on now)
# Routes via the single *.demo.tanglement.ai wildcard site (DNS-01, Cloudflare): no per-demo certificate.
# Builds projects/<project> for arm64 in CI, then pulls and (re)starts it on its Oracle demo box.
set -euo pipefail
P=${1:?usage: deploy-oracle.sh <project> [--no-build]}
REPO=MarcBittner/ai-portfolio
IMG=ghcr.io/marcbittner/aip-$P:latest
ROOT=$(git rev-parse --show-toplevel)
. "$ROOT/scripts/demo-box.sh"
[ -f "$ROOT/projects/$P/Dockerfile" ] || { echo "no Dockerfile in projects/$P"; exit 1; }

MEM=256m CPUS=0.5 HOSTNAME_=$P EXTRA_ENV= DATA_DIR=
[ -f "$ROOT/projects/$P/oracle.conf" ] && . "$ROOT/projects/$P/oracle.conf"

if [ "${2:-}" != "--no-build" ]; then
  gh workflow run oracle-image.yml -R $REPO -f project="$P" >/dev/null
  sleep 8
  RUN=$(gh run list -R $REPO --workflow oracle-image.yml -L 20 --json databaseId,displayTitle -q "[.[]|select(.displayTitle==\"oracle-image $P\")][0].databaseId")
  # one REST call per poll: gh run watch polls several endpoints a minute and ~40 lanes exhaust the core quota
  while :; do
    left=$(gh api rate_limit -q .resources.core.remaining 2>/dev/null || echo 9999)
    if [ "$left" -lt 500 ]; then sleep 300; continue; fi
    st=$(gh run view "$RUN" -R $REPO --json status,conclusion -q '.status+" "+.conclusion' 2>/dev/null || echo "")
    case "$st" in
      "completed success") break ;;
      completed*) echo "image build failed: run $RUN ($st)"; exit 1 ;;
    esac
    sleep "${DEPLOY_POLL_S:-120}"
  done
  echo "built run $RUN"
fi

PREV=$(box_of "$P")
BOX=${ORACLE_TARGET:-$PREV}
SSH="box_ssh $BOX"
DOCKER=$(box_docker "$BOX")
ensure_gateway "$BOX"
ghcr_login "$BOX"
$SSH bash -s <<REMOTE
set -euo pipefail
$DOCKER pull -q $IMG >/dev/null
$DOCKER rm -f demo-$P >/dev/null 2>&1 || true
touch /opt/demos/env/$P.env
$DOCKER run -d --name demo-$P --network demos --network-alias $P \
  --restart unless-stopped --memory $MEM --memory-swap $MEM --cpus $CPUS --pids-limit 256 \
  --read-only --tmpfs /tmp:size=64m --cap-drop ALL --security-opt no-new-privileges --label aip.demo=1 \
  ${DATA_DIR:+-v demo-$P-data:$DATA_DIR} \
  -e PORT=8080 -e LLM_GATEWAY_URL=http://llm-gateway:8080 $EXTRA_ENV --env-file /opt/demos/env/$P.env $IMG >/dev/null
$DOCKER logout ghcr.io >/dev/null 2>&1 || true
REMOTE

if [ "$BOX" = A1 ]; then
  $SSH bash -s <<REMOTE
set -euo pipefail
rm -f /opt/demos/caddy/$P.caddy
printf '@%s host %s.%s\nhandle @%s {\n\treverse_proxy demo-%s:8080\n}\n' "$P" "$HOSTNAME_" "$DOMAIN" "$P" "$P" > /opt/demos/wild/$P.caddy
docker exec keycloak-caddy-1 caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1
REMOTE
else
  edge_route "$BOX" "$P" "$HOSTNAME_.$DOMAIN"
  wait_edge "$BOX" "$HOSTNAME_.$DOMAIN" || { echo "health check failed on box $BOX"; $SSH "sudo docker logs --tail 30 demo-$P" || true; exit 1; }
  point_a1 "$BOX" "$P" "$HOSTNAME_.$DOMAIN"
  box_ssh A1 "docker rm -f demo-$P >/dev/null 2>&1 || true"
fi
[ "$PREV" = "$BOX" ] || [ "$PREV" = A1 ] || box_ssh "$PREV" "sudo docker rm -f demo-$P >/dev/null 2>&1 || true"
record_box "$ROOT/scripts/demo-hosts.json" "$P" "$BOX"

if public_ok "$HOSTNAME_.$DOMAIN"; then
  echo "OK https://$HOSTNAME_.$DOMAIN/health on $BOX (no prewarm here: the coordinator runs one scripts/prewarm.sh per batch)"; exit 0
fi
echo "health check failed: https://$HOSTNAME_.$DOMAIN/health"; $SSH "$DOCKER logs --tail 30 demo-$P" || true; exit 1
