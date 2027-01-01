#!/bin/sh
set -e
# Every set of servers is throwaway: folders from an earlier start are removed first.
rm -rf /tmp/dupfix-*
exec python -m dupfix
