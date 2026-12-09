#!/usr/bin/env bash
# Deploys Order Ledger as a systemd service on a Linux server (needs the .NET 8 ASP.NET runtime).
# Usage: sudo ./deploy-systemd.sh [--sql '<connection string>'] [--prefix /opt/orderledger] [--port 8080]
# For real Shopify webhooks, add Shopify__WebhookSecret=... to /etc/orderledger/orderledger.env.
set -euo pipefail
PREFIX=/opt/orderledger PORT=8080 SQL=
while [ $# -gt 0 ]; do
  case "$1" in
    --sql) SQL=$2; shift 2 ;;
    --prefix) PREFIX=$2; shift 2 ;;
    --port) PORT=$2; shift 2 ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
case "$PREFIX" in
  /opt/?*|/srv/?*) ;;
  *) echo "--prefix must be a directory under /opt or /srv: its contents are replaced"; exit 2 ;;
esac
[[ "$PREFIX" == *..* ]] && { echo "--prefix must not contain '..'"; exit 2; }
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

dotnet publish "$ROOT/src/OrderLedger.Api/OrderLedger.Api.csproj" -c Release -o "$STAGE"
[ -d "$ROOT/web/dist/web/browser" ] && cp -r "$ROOT/web/dist/web/browser" "$STAGE/wwwroot"

id orderledger >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin orderledger
mkdir -p "$PREFIX"
rm -rf "${PREFIX:?}"/*
cp -r "$STAGE"/. "$PREFIX"/
# Owned by root: the service can read its own binaries but not replace them.
chown -R root:orderledger "$PREFIX"
chmod -R u=rwX,g=rX,o= "$PREFIX"

STORE=memory; [ -n "$SQL" ] && STORE=sqlserver
install -d -m 750 /etc/orderledger
umask 027
{
  echo "Store__Kind=$STORE"
  echo "ASPNETCORE_URLS=http://0.0.0.0:$PORT"
  [ -n "$SQL" ] && echo "ConnectionStrings__Sql=$SQL"
} > /etc/orderledger/orderledger.env
chmod 640 /etc/orderledger/orderledger.env
chgrp orderledger /etc/orderledger/orderledger.env

sed "s#@PREFIX@#$PREFIX#g" "$(dirname "$0")/orderledger.service" > /etc/systemd/system/orderledger.service
systemctl daemon-reload
systemctl enable --now orderledger
systemctl restart orderledger

for _ in $(seq 1 20); do
  if curl -fsS "http://localhost:$PORT/health"; then echo; exit 0; fi
  sleep 1
done
journalctl -u orderledger -n 30 --no-pager
exit 1
