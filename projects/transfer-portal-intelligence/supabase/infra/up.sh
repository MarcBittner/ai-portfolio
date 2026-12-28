#!/bin/bash
# Runs on the DSC host as a sudo-capable user. Idempotent: secrets are generated once into /etc/${P}/env (root, 0600).
set -euo pipefail
P=${STACK:-tpi-sb}
ETC=${ETC:-/etc/$P}
SUDO=${SUDO-sudo}
ENVF=$ETC/env
NET=${NET:-demos2}
PG_IMG=supabase/postgres:15.8.1.060
REST_IMG=postgrest/postgrest:v12.2.12
AUTH_IMG=supabase/gotrue:v2.174.0
D="${DOCKER:-sudo -n docker}"
avail=$(awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo)
[ "$avail" -ge "${MIN_MB:-7000}" ] || { echo "refusing: MemAvailable ${avail} MB under ${MIN_MB:-7000}"; exit 1; }

if ! $SUDO test -f $ENVF; then
  $SUDO mkdir -p $ETC
  P=$P python3 - <<'PY' | $SUDO tee $ENVF >/dev/null
import os, secrets, hmac, hashlib, base64, json, time
def b(x): return base64.urlsafe_b64encode(x).rstrip(b"=")
secret = secrets.token_hex(32)
def jwt(role):
    h = b(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
    p = b(json.dumps({"role":role,"iss":os.environ["P"],"iat":int(time.time()),"exp":int(time.time())+5*365*86400}).encode())
    s = b(hmac.new(secret.encode(), h+b"."+p, hashlib.sha256).digest())
    return (h+b"."+p+b"."+s).decode()
print(f"JWT_SECRET={secret}")
print(f"POSTGRES_PASSWORD={secrets.token_hex(20)}")
print(f"ANON_KEY={jwt('anon')}")
print(f"SERVICE_KEY={jwt('service_role')}")
PY
  $SUDO chmod 600 $ENVF
fi
set -a; eval "$($SUDO cat $ENVF)"; set +a

$D volume create ${P}-pgdata >/dev/null
COMMON="--network $NET --restart unless-stopped --label aip.${P}=1 --security-opt no-new-privileges"

if ! $D ps -a --format '{{.Names}}' | grep -qx ${P}-db; then
  $D run -d --name ${P}-db $COMMON --memory 768m --memory-swap 768m --cpus 2 \
    -v ${P}-pgdata:/var/lib/postgresql/data \
    -e POSTGRES_PASSWORD="$POSTGRES_PASSWORD" -e POSTGRES_HOST=/var/run/postgresql -e PGPORT=5432 -e POSTGRES_PORT=5432 \
    -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGDATABASE=postgres -e POSTGRES_DB=postgres -e JWT_SECRET="$JWT_SECRET" -e JWT_EXP=3600 \
    $PG_IMG postgres -c config_file=/etc/postgresql/postgresql.conf -c shared_buffers=128MB -c max_connections=60 -c work_mem=4MB -c log_min_messages=warning >/dev/null
fi
$D start ${P}-db >/dev/null
for i in $(seq 1 60); do $D exec ${P}-db pg_isready -U supabase_admin -h 127.0.0.1 >/dev/null 2>&1 && break; sleep 3; done
sleep 5
PSQL="$D exec -i -e PGPASSWORD=$POSTGRES_PASSWORD ${P}-db psql -v ON_ERROR_STOP=1 -U supabase_admin -h 127.0.0.1 -d postgres"
$PSQL <<SQL
ALTER USER authenticator WITH PASSWORD '$POSTGRES_PASSWORD';
ALTER USER supabase_auth_admin WITH PASSWORD '$POSTGRES_PASSWORD';
ALTER USER postgres WITH PASSWORD '$POSTGRES_PASSWORD';
SQL

# Visitors' data is disposable. Waiting for a busy disk on each commit stalled every page for two to four seconds.
[ "$P" = tpi-sb ] || $PSQL -q -c "alter system set synchronous_commit = off" -c "select pg_reload_conf()" </dev/null >/dev/null

if ! $D ps -a --format '{{.Names}}' | grep -qx ${P}-auth; then
  $D run -d --name ${P}-auth $COMMON --memory 128m --memory-swap 128m --cpus 0.5 \
    -e GOTRUE_API_HOST=0.0.0.0 -e GOTRUE_API_PORT=9999 -e API_EXTERNAL_URL=http://${P}-proxy:8000 \
    -e GOTRUE_DB_DRIVER=postgres -e GOTRUE_DB_DATABASE_URL="postgres://supabase_auth_admin:$POSTGRES_PASSWORD@${P}-db:5432/postgres" \
    -e GOTRUE_SITE_URL=http://${P}-proxy:8000 -e GOTRUE_DISABLE_SIGNUP=false \
    -e GOTRUE_JWT_ADMIN_ROLES=service_role -e GOTRUE_JWT_AUD=authenticated -e GOTRUE_JWT_DEFAULT_GROUP_NAME=authenticated \
    -e GOTRUE_JWT_EXP=3600 -e GOTRUE_JWT_SECRET="$JWT_SECRET" \
    -e GOTRUE_EXTERNAL_EMAIL_ENABLED=false -e GOTRUE_EXTERNAL_PHONE_ENABLED=false -e GOTRUE_MAILER_AUTOCONFIRM=true \
    -e GOTRUE_EXTERNAL_ANONYMOUS_USERS_ENABLED=true -e GOTRUE_RATE_LIMIT_ANONYMOUS_USERS=900 \
    $AUTH_IMG >/dev/null
fi
$D start ${P}-auth >/dev/null

if ! $D ps -a --format '{{.Names}}' | grep -qx ${P}-rest; then
  $D run -d --name ${P}-rest $COMMON --memory 256m --memory-swap 256m --cpus 1 \
    -e PGRST_DB_URI="postgres://authenticator:$POSTGRES_PASSWORD@${P}-db:5432/postgres" -e PGRST_DB_SCHEMAS=public \
    -e PGRST_DB_ANON_ROLE=anon -e PGRST_JWT_SECRET="$JWT_SECRET" -e PGRST_DB_MAX_ROWS=5000 -e PGRST_DB_POOL=8 \
    $REST_IMG >/dev/null
fi
$D start ${P}-rest >/dev/null

sed "s/tpi-sb/$P/g" "$(dirname "$(readlink -f "$0")")/nginx.conf" | $SUDO tee $ETC/nginx.conf >/dev/null
$D rm -f ${P}-proxy >/dev/null 2>&1 || true
$D run -d --name ${P}-proxy $COMMON --memory 32m --memory-swap 32m --cpus 0.5 -v $ETC/nginx.conf:/etc/nginx/conf.d/default.conf:ro nginx:alpine >/dev/null
echo up
