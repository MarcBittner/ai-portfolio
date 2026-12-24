#!/bin/sh
# Key files of live systems from before a restart are worthless; none is kept.
set -e
rm -rf /tmp/lossmap-*
exec lossmap-web
