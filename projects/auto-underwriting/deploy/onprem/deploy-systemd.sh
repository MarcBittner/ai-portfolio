#!/usr/bin/env bash
# Deploys Auto Underwriting as a systemd service on a Linux server (needs the .NET 8 ASP.NET runtime).
# Usage: sudo ./deploy-systemd.sh [--sql '<connection string>'] [--no-migrate | --migrate] [--prefix /opt/underwriting] [--port 8080]
# A redeploy keeps the connection string, --no-migrate and the SSN hash key (Pii__Pepper, made on the first deploy).
# --migrate turns schema migration back on.
# The demo is always off: its controls are anonymous and destructive, and this service listens on every interface.
set -euo pipefail
PREFIX=/opt/underwriting PORT=8080 SQL= NO_MIGRATE= MIGRATE=
ENV_FILE=/etc/underwriting/underwriting.env
while [ $# -gt 0 ]; do
  case "$1" in
    --sql) SQL=$2; shift 2 ;;
    --no-migrate) NO_MIGRATE=1; shift ;;
    --migrate) MIGRATE=1; shift ;;
    --prefix) PREFIX=$2; shift 2 ;;
    --port) PORT=$2; shift 2 ;;
    *) echo "unknown option $1"; exit 2 ;;
  esac
done
# Resolved first: /opt/. or /opt// would otherwise pass and have all of /opt removed.
PREFIX=$(realpath -m -- "$PREFIX")
case "$PREFIX" in
  /opt/?*|/srv/?*) ;;
  *) echo "--prefix must be a directory under /opt or /srv: its contents are replaced"; exit 2 ;;
esac
if [ -n "$MIGRATE" ] && [ -n "$NO_MIGRATE" ]; then echo "use --migrate or --no-migrate, not both"; exit 2; fi
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT

dotnet publish "$ROOT/src/Underwriting.Api/Underwriting.Api.csproj" -c Release -o "$STAGE"
if [ -d "$ROOT/web/dist/web/browser" ]; then
  rm -rf "$STAGE/wwwroot"
  cp -r "$ROOT/web/dist/web/browser" "$STAGE/wwwroot"
else
  echo "warning: web/dist/web/browser not found, deploying without the UI (build the web app first)" >&2
fi

id underwriting >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin underwriting
mkdir -p "$PREFIX"
rm -rf "${PREFIX:?}"/*
cp -r "$STAGE"/. "$PREFIX"/
# Owned by root: the service can read its own binaries but not replace them.
chown -R root:underwriting "$PREFIX"
chmod -R u=rwX,g=rX,o= "$PREFIX"

install -d -m 750 /etc/underwriting
chgrp underwriting /etc/underwriting
# A new pepper would orphan every stored SSN hash.
# systemd treats a backslash in EnvironmentFile as an escape (HOST\SQLEXPRESS), so it is stored doubled.
kept() { if [ -f "$ENV_FILE" ]; then sed -n "s/^$1=//p" "$ENV_FILE" | sed 's/\\\\/\\/g'; fi; }
PEPPER=$(kept Pii__Pepper)
[ -n "$PEPPER" ] || PEPPER=$(head -c 32 /dev/urandom | base64 -w0)
[ -n "$SQL" ] || SQL=$(kept ConnectionStrings__Sql)
if [ -z "$MIGRATE" ] && [ "$(kept Db__Migrate)" = false ]; then NO_MIGRATE=1; fi
STORE=memory; [ -n "$SQL" ] && STORE=sqlserver
umask 027
{
  echo "Store__Kind=$STORE"
  echo "ASPNETCORE_URLS=http://0.0.0.0:$PORT"
  echo "Pii__Pepper=$PEPPER"
  echo "Demo__Enabled=false"
  if [ -n "$NO_MIGRATE" ]; then echo "Db__Migrate=false"; fi
  if [ -n "$SQL" ]; then printf '%s\n' "ConnectionStrings__Sql=${SQL//\\/\\\\}"; fi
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
