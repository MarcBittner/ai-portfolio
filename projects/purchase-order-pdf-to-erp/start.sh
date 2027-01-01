#!/bin/sh
# Two processes: the ERP stand-in with its own database, then the app. Both databases are throwaway.
set -e
DATA=${DATA_DIR:-/tmp/poerp}
rm -rf "$DATA"
mkdir -p "$DATA"
python -m poerp.erp --db "$DATA/erp.db" --port 8091 &
export DESK_DB="$DATA/desk.db" ERP_URL="http://127.0.0.1:8091"
# The app answers /health only once the ERP does.
exec python -m poerp
