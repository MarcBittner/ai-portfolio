#!/usr/bin/env bash
# Creates the $0 Azure deployment: Azure SQL Database on the free offer (auto-pauses when the free vCore seconds run out)
# plus an App Service on the Free F1 Linux plan, then deploys the app in SQL Server mode.
# Usage: scripts/deploy-azure.sh [resource-group] [region]      (needs `az login` and an active subscription)
# The SQL admin password is generated and written only to $SECRETS (default ~/.orderledger-azure.env, mode 600), never to git.
set -euo pipefail
RG=${1:-orderledger-rg} LOC=${2:-westus2}
SECRETS=${SECRETS:-$HOME/.orderledger-azure.env}
HERE=$(cd "$(dirname "$0")/.." && pwd)

az account show --query '{subscription:name,state:state}' -o tsv >/dev/null || { echo "az login first, and the account needs a subscription"; exit 1; }

SUFFIX=$(printf '%s' "$(az account show --query id -o tsv)$RG" | sha1sum | cut -c1-8)
SQL=orderledger-sql-$SUFFIX APP=orderledger-api-$SUFFIX PLAN=orderledger-plan
ADMIN=orderledgeradmin
if [ -f "$SECRETS" ]; then
  . "$SECRETS"
else
  PW="Ol-$(openssl rand -hex 12)-9aA"
  # Saved before any resource exists, so a failed run does not lose the password of a server it created.
  (umask 077; printf 'PW=%s\n' "$PW" > "$SECRETS")
fi

az group create -n "$RG" -l "$LOC" -o none
az sql server create -g "$RG" -n "$SQL" -l "$LOC" -u "$ADMIN" -p "$PW" --minimal-tls-version 1.2 -o none
az sql db create -g "$RG" -s "$SQL" -n orders --edition GeneralPurpose --family Gen5 --capacity 2 --compute-model Serverless \
  --use-free-limit --free-limit-exhaustion-behavior AutoPause --auto-pause-delay 60 --backup-storage-redundancy Local -o none
az sql server firewall-rule create -g "$RG" -s "$SQL" -n AllowAzureServices --start-ip-address 0.0.0.0 --end-ip-address 0.0.0.0 -o none

az appservice plan create -g "$RG" -n "$PLAN" --is-linux --sku F1 -o none
az webapp create -g "$RG" -p "$PLAN" -n "$APP" --runtime "DOTNETCORE:8.0" -o none
az webapp update -g "$RG" -n "$APP" --https-only true -o none
az webapp config set -g "$RG" -n "$APP" --min-tls-version 1.2 --ftps-state Disabled -o none
CONN="Server=tcp:$SQL.database.windows.net,1433;Database=orders;User ID=$ADMIN;Password=$PW;Encrypt=True;TrustServerCertificate=False;"
az webapp config appsettings set -g "$RG" -n "$APP" --settings Store__Kind=sqlserver "ConnectionStrings__Sql=$CONN" -o none
umask 077
printf 'RG=%s\nSQL=%s\nAPP=%s\nPW=%s\nURL=https://%s.azurewebsites.net\n' "$RG" "$SQL" "$APP" "$PW" "$APP" > "$SECRETS"

OUT=$(mktemp -d)
dotnet publish "$HERE/src/OrderLedger.Api" -c Release -o "$OUT/pub"
[ -d "$HERE/web/dist/web/browser" ] && cp -r "$HERE/web/dist/web/browser" "$OUT/pub/wwwroot"
(cd "$OUT/pub" && zip -qr ../app.zip .)
az webapp deploy -g "$RG" -n "$APP" --src-path "$OUT/app.zip" --type zip -o none
echo "Deployed: https://$APP.azurewebsites.net"
for _ in $(seq 1 30); do curl -fsS "https://$APP.azurewebsites.net/health" && { echo; exit 0; }; sleep 5; done
echo "health check did not answer; see: az webapp log tail -g $RG -n $APP"; exit 1
