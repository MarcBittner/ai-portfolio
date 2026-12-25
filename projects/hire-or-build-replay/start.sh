#!/bin/sh
# No sessions or signed cookies are used, so a fresh key on each start loses nothing.
set -e
export SECRET_KEY_BASE="${SECRET_KEY_BASE:-$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')}"
rm -rf tmp/pids
exec bundle exec puma -C config/puma.rb
