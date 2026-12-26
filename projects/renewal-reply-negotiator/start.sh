#!/bin/sh
set -e
export DB_PATH="${DB_PATH:-/tmp/negotiator/desk.db}"
# A restart in the same container must not meet the files of the last run.
rm -rf /tmp/negotiator && mkdir -p /tmp/negotiator
exec python -m negotiator
