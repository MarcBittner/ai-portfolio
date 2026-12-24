#!/bin/sh
set -e
rm -f /opt/pg/postmaster.pid
pg_ctl -D /opt/pg -o "-c listen_addresses='' -k /tmp -c shared_buffers=48MB -c max_connections=20" -w -t 120 start >/dev/null
exec uvicorn settlement_report_desk.app:app --host 0.0.0.0 --port "${PORT:-8080}"
