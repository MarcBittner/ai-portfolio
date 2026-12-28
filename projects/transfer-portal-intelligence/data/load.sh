#!/bin/bash
# Replaces the real-player tables with the CSV files of data/build_*.py, in one transaction. PSQL = the command that opens the database.
# usage: PSQL="docker exec -i DB psql -U supabase_admin -h 127.0.0.1 -d postgres" OUT=/path/to/out bash data/load.sh
set -euo pipefail
T="r_teams r_players r_seasons r_portal r_needs r_backtest r_moveup r_insights"
{
  echo "\\set ON_ERROR_STOP on"; echo "begin;"
  for t in $T; do
    echo "delete from $t;"
    for s in football basketball; do
      f="$OUT/$s/$t.csv"; [ -s "$f" ] || { echo "missing $f" >&2; exit 1; }
      echo "\\copy $t ($(head -1 "$f" | tr -d '\r')) from pstdin with (format csv, header true)"; cat "$f"; echo '\.'
    done
  done
  echo "commit;"; for t in $T; do echo "analyze $t; select '$t', count(*) from $t;"; done
} | $PSQL -q -At
