#!/bin/sh
set -e
export PORT="${PORT:-8080}"
GATEWAY_URL="http://127.0.0.1:$PORT" PORT=3000 HOSTNAME=127.0.0.1 NODE_OPTIONS=--max-old-space-size=128 node /app/web/server.js &

export KONG_DATABASE=off KONG_DECLARATIVE_CONFIG=/app/gateway/kong.yml
export KONG_PROXY_LISTEN="0.0.0.0:$PORT" KONG_ADMIN_LISTEN=off KONG_STATUS_LISTEN=off KONG_ADMIN_GUI_LISTEN=off
export KONG_PLUGINS=bundled,member-experiment,route-stats,prompt-guard
export KONG_LUA_PACKAGE_PATH="/app/gateway/?.lua;;"
export KONG_NGINX_HTTP_LUA_SHARED_DICT="member_stats 2m"
export KONG_NGINX_WORKER_PROCESSES=1 KONG_MEM_CACHE_SIZE=16m KONG_PROXY_ACCESS_LOG=off KONG_ANONYMOUS_REPORTS=off
export KONG_PREFIX=/tmp/kong KONG_NGINX_DAEMON=off
rm -rf "$KONG_PREFIX"
kong prepare -p "$KONG_PREFIX"
exec /usr/local/openresty/nginx/sbin/nginx -p "$KONG_PREFIX" -c nginx.conf
