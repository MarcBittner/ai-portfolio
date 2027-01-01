#!/bin/sh
# usage: db-start.sh SERVER_FOLDER MARIADBD    starts the server unless it already runs
dir=$1
if [ -f "$dir/db.pid" ] && grep -q '^State:.[^Z]' "/proc/$(cat "$dir/db.pid")/status" 2>/dev/null; then
  exit 0
fi
rm -f "$dir/db.pid"
setsid "$2" --defaults-file="$dir/my.cnf" >>"$dir/err.log" 2>&1 </dev/null &
# The pid file is written by the server itself; wait so the caller can rely on it.
for _ in $(seq 1 300); do [ -f "$dir/db.pid" ] && exit 0; sleep 0.1; done
tail -5 "$dir/err.log" >&2
exit 1
