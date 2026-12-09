#!/usr/bin/env bash
# Deploys Auto Underwriting as a systemd service on a Linux server (needs the .NET 8 ASP.NET runtime).
# Usage: sudo ./deploy-systemd.sh [--sql '<connection string>'] [--prefix /opt/underwriting] [--port 8080]
# The key for SSN hashes (Pii__Pepper) is made on the first deploy and kept after that.
set -euo pipefail
PREFIX=/opt/underwriting PORT=8080 SQL=
ENV_FILE=/etc/underwriting/underwriting.env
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

dotnet publish "$ROOT/src/Underwriting.Api/Underwriting.Api.csproj" -c Release -o "$STAGE"
[ -d "$ROOT/web/dist/web/browser" ] && cp -r "$ROOT/web/dist/web/browser" "$STAGE/wwwroot"

id underwriting >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin underwriting
mkdir -p "$PREFIX"
rm -rf "${PREFIX:?}"/*
cp -r "$STAGE"/. "$PREFIX"/
# Owned by root: the service can read its own binaries but not replace them.
chown -R root:underwriting "$PREFIX"
chmod -R u=rwX,g=rX,o= "$PREFIX"

STORE=memory; [ -n "$SQL" ] && STORE=sqlserver
install -d -m 750 /etc/underwriting
chgrp underwriting /etc/underwriting
# A new pepper would orphan every stored SSN hash.
PEPPER=
[ -f "$ENV_FILE" ] && PEPPER=$(sed -n 's/^Pii__Pepper=//p' "$ENV_FILE")
[ -n "$PEPPER" ] || PEPPER=$(head -c 32 /dev/urandom | base64 -w0)
umask 027
{
  echo "Store__Kind=$STORE"
  echo "ASPNETCORE_URLS=http://0.0.0.0:$PORT"
  echo "Pii__Pepper=$PEPPER"
  if [ -n "$SQL" ]; then echo "ConnectionStrings__Sql=$SQL"; fi
} > "$ENV_FILE"
chmod 640 "$ENV_FILE"
chgrp underwriting "$ENV_FILE"

sed "s#@PREFIX@#$PREFIX#g" "$(dirname "$0")/underwriting.service" > /etc/systemd/system/underwriting.service
systemctl daemon-reload
systemctl enable --now underwriting
systemctl restart underwriting

for _ in $(seq 1 20); do
  if curl -fsS "http://localhost:$PORT/health"; then echo; exit 0; fi
  sleep 1
done
journalctl -u underwriting -n 30 --no-pager
exit 1
