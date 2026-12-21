#!/bin/bash
# Runs on the DSC host as a sudo-capable user. Idempotent: secrets are generated once into /etc/rsl-sb/env (root, 0600); put infra/nginx.conf at /etc/rsl-sb/nginx.conf first.
set -euo pipefail
ENVF=/etc/rsl-sb/env
NET=demos2
PG_IMG=supabase/postgres:15.8.1.060
REST_IMG=postgrest/postgrest:v12.2.12
AUTH_IMG=supabase/gotrue:v2.174.0
D="sudo -n docker"
avail=$(awk '/^MemAvailable:/{print int($2/1024)}' /proc/meminfo)
[ "$avail" -ge 7000 ] || { echo "refusing: MemAvailable ${avail} MB under 7000"; exit 1; }

if ! sudo test -f $ENVF; then
  sudo mkdir -p /etc/rsl-sb
  python3 - <<'PY' | sudo tee $ENVF >/dev/null
import secrets, hmac, hashlib, base64, json, time
def b(x): return base64.urlsafe_b64encode(x).rstrip(b"=")
secret = secrets.token_hex(32)
def jwt(role):
    h = b(json.dumps({"alg":"HS256","typ":"JWT"}).encode())
    p = b(json.dumps({"role":role,"iss":"rsl-sb","iat":int(time.time()),"exp":int(time.time())+5*365*86400}).encode())
    s = b(hmac.new(secret.encode(), h+b"."+p, hashlib.sha256).digest())
    return (h+b"."+p+b"."+s).decode()
print(f"JWT_SECRET={secret}")
print(f"POSTGRES_PASSWORD={secrets.token_hex(20)}")
print(f"ANON_KEY={jwt('anon')}")
print(f"SERVICE_KEY={jwt('service_role')}")
PY
  sudo chmod 600 $ENVF
fi
set -a; eval "$(sudo cat $ENVF)"; set +a

$D volume create rsl-sb-pgdata >/dev/null
COMMON="--network $NET --restart unless-stopped --label aip.rsl-sb=1 --security-opt no-new-privileges"

if ! $D ps -a --format '{{.Names}}' | grep -qx rsl-sb-db; then
  $D run -d --name rsl-sb-db $COMMON --memory 768m --memory-swap 768m --cpus 2 \
    -v rsl-sb-pgdata:/var/lib/postgresql/data \
    -e POSTGRES_PASSWORD="$POSTGRES_PASSWORD" -e POSTGRES_HOST=/var/run/postgresql -e PGPORT=5432 -e POSTGRES_PORT=5432 \
    -e PGPASSWORD="$POSTGRES_PASSWORD" -e PGDATABASE=postgres -e POSTGRES_DB=postgres -e JWT_SECRET="$JWT_SECRET" -e JWT_EXP=3600 \
    $PG_IMG postgres -c config_file=/etc/postgresql/postgresql.conf -c shared_buffers=128MB -c max_connections=60 -c work_mem=4MB -c log_min_messages=warning >/dev/null
fi
$D start rsl-sb-db >/dev/null
for i in $(seq 1 60); do $D exec rsl-sb-db pg_isready -U supabase_admin -h 127.0.0.1 >/dev/null 2>&1 && break; sleep 3; done
sleep 5
PSQL="$D exec -i -e PGPASSWORD=$POSTGRES_PASSWORD rsl-sb-db psql -v ON_ERROR_STOP=1 -U supabase_admin -h 127.0.0.1 -d postgres"
$PSQL <<SQL
ALTER USER authenticator WITH PASSWORD '$POSTGRES_PASSWORD';
ALTER USER supabase_auth_admin WITH PASSWORD '$POSTGRES_PASSWORD';
ALTER USER postgres WITH PASSWORD '$POSTGRES_PASSWORD';
SQL

if ! $D ps -a --format '{{.Names}}' | grep -qx rsl-sb-auth; then
  $D run -d --name rsl-sb-auth $COMMON --memory 128m --memory-swap 128m --cpus 0.5 \
    -e GOTRUE_API_HOST=0.0.0.0 -e GOTRUE_API_PORT=9999 -e API_EXTERNAL_URL=http://rsl-sb-proxy:8000 \
    -e GOTRUE_DB_DRIVER=postgres -e GOTRUE_DB_DATABASE_URL="postgres://supabase_auth_admin:$POSTGRES_PASSWORD@rsl-sb-db:5432/postgres" \
    -e GOTRUE_SITE_URL=http://rsl-sb-proxy:8000 -e GOTRUE_DISABLE_SIGNUP=false \
    -e GOTRUE_JWT_ADMIN_ROLES=service_role -e GOTRUE_JWT_AUD=authenticated -e GOTRUE_JWT_DEFAULT_GROUP_NAME=authenticated \
    -e GOTRUE_JWT_EXP=3600 -e GOTRUE_JWT_SECRET="$JWT_SECRET" \
    -e GOTRUE_EXTERNAL_EMAIL_ENABLED=false -e GOTRUE_EXTERNAL_PHONE_ENABLED=false -e GOTRUE_MAILER_AUTOCONFIRM=true \
    -e GOTRUE_EXTERNAL_ANONYMOUS_USERS_ENABLED=true -e GOTRUE_RATE_LIMIT_ANONYMOUS_USERS=900 -e GOTRUE_RATE_LIMIT_HEADER=X-Forwarded-For \
    $AUTH_IMG >/dev/null
fi
$D start rsl-sb-auth >/dev/null

if ! $D ps -a --format '{{.Names}}' | grep -qx rsl-sb-rest; then
  $D run -d --name rsl-sb-rest $COMMON --memory 256m --memory-swap 256m --cpus 1 \
    -e PGRST_DB_URI="postgres://authenticator:$POSTGRES_PASSWORD@rsl-sb-db:5432/postgres" -e PGRST_DB_SCHEMAS=public \
    -e PGRST_DB_ANON_ROLE=anon -e PGRST_JWT_SECRET="$JWT_SECRET" -e PGRST_DB_MAX_ROWS=5000 -e PGRST_DB_POOL=8 \
    $REST_IMG >/dev/null
fi
$D start rsl-sb-rest >/dev/null

$D rm -f rsl-sb-proxy >/dev/null 2>&1 || true
$D run -d --name rsl-sb-proxy $COMMON --memory 32m --memory-swap 32m --cpus 0.5 -v /etc/rsl-sb/nginx.conf:/etc/nginx/conf.d/default.conf:ro nginx:alpine >/dev/null
echo up
