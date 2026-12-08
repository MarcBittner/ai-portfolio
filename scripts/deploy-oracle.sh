#!/usr/bin/env bash
# Usage: scripts/deploy-oracle.sh <project> [--no-build]
# Routes via the single *.demo.tanglement.ai wildcard site (DNS-01, Cloudflare): no per-demo certificate.
# Builds projects/<project> for arm64 in CI, then pulls and (re)starts it on the Oracle demo host.
set -euo pipefail
P=${1:?usage: deploy-oracle.sh <project> [--no-build]}
HOST=${ORACLE_HOST:-163.192.37.31}
KEY=${ORACLE_KEY:-/gits/cover/docs/spec/untracked/oci_keycloak_ssh}
DOMAIN=${DEMO_DOMAIN:-demo.tanglement.ai}
REPO=MarcBittner/ai-portfolio
IMG=ghcr.io/marcbittner/aip-$P:latest
ROOT=$(git rev-parse --show-toplevel)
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

SSH="ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -i $KEY ubuntu@$HOST"
gh auth token | $SSH 'docker login ghcr.io -u MarcBittner --password-stdin >/dev/null 2>&1'
$SSH bash -s <<REMOTE
set -euo pipefail
docker pull -q $IMG >/dev/null
docker rm -f demo-$P >/dev/null 2>&1 || true
touch /opt/demos/env/$P.env
docker run -d --name demo-$P --network demos --network-alias $P \
  --restart unless-stopped --memory $MEM --memory-swap $MEM --cpus $CPUS --pids-limit 256 \
  --read-only --tmpfs /tmp:size=64m --cap-drop ALL --security-opt no-new-privileges \
  ${DATA_DIR:+-v demo-$P-data:$DATA_DIR} \
  -e PORT=8080 -e LLM_GATEWAY_URL=http://llm-gateway:8080 $EXTRA_ENV --env-file /opt/demos/env/$P.env $IMG >/dev/null
rm -f /opt/demos/caddy/$P.caddy
printf '@%s host %s.%s\nhandle @%s {\n\treverse_proxy demo-%s:8080\n}\n' "$P" "$HOSTNAME_" "$DOMAIN" "$P" "$P" > /opt/demos/wild/$P.caddy
docker exec keycloak-caddy-1 caddy reload --config /etc/caddy/Caddyfile >/dev/null 2>&1
docker logout ghcr.io >/dev/null 2>&1 || true
REMOTE

URL=https://$HOSTNAME_.$DOMAIN
code=000
for i in $(seq 1 40); do
  code=$(curl -s -o /dev/null -w '%{http_code}' "$URL/health" || true)
  [ "$code" = 200 ] && { echo "OK $URL/health"; "$ROOT/scripts/prewarm.sh" >/dev/null 2>&1 || echo "prewarm incomplete (run scripts/prewarm.sh)"; exit 0; }
  sleep 3
done
echo "health check failed ($code): $URL/health"; $SSH "docker logs --tail 30 demo-$P" || true; exit 1
