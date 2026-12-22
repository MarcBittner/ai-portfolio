#!/bin/bash
# Runs on the standby machine after ../up.sh and ../migrate.sh: the app, the tunnel connector and the watcher.
# Expects in /etc/tpi-sb: env, app.env (the primary app's settings), tunnel.env (written by standby.py cloud), watch.env (CF_TOKEN).
set -euo pipefail
IMG=${APP_IMG:-aip-dsc-transfer-portal-intelligence-ask:ffe6617b}
HERE=$(cd "$(dirname "$0")" && pwd)
D="sudo -n docker"
COMMON="--network demos2 --restart unless-stopped --label aip.tpi-sb=1 --security-opt no-new-privileges --cap-drop ALL --pids-limit 256 --log-opt max-size=5m --log-opt max-file=2"
# The data here is generated and disposable. Waiting for a busy disk on each commit made page actions time out.
$D exec tpi-sb-db psql -q -U supabase_admin -h /var/run/postgresql -d postgres -c "alter system set synchronous_commit = off" -c "select pg_reload_conf()" >/dev/null
$D rm -f tpi-sb-app >/dev/null 2>&1 || true
$D run -d --name tpi-sb-app $COMMON --memory 384m --memory-swap 384m --cpus 1 --env-file /etc/tpi-sb/app.env "$IMG" >/dev/null
$D rm -f tpi-sb-tunnel >/dev/null 2>&1 || true
$D run -d --name tpi-sb-tunnel $COMMON --memory 128m --memory-swap 128m --cpus 0.5 --env-file /etc/tpi-sb/tunnel.env cloudflare/cloudflared:latest tunnel --no-autoupdate run >/dev/null
sudo install -D -m 755 "$HERE/standby.py" /opt/tpi-standby/standby.py
sudo install -m 644 "$HERE/tpi-standby-watch.service" /etc/systemd/system/tpi-standby-watch.service
sudo systemctl daemon-reload
sudo systemctl enable -q tpi-standby-watch
sudo systemctl restart tpi-standby-watch
echo up
