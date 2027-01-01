#!/bin/sh
# The shell stays as process 1: while it waits it also collects the server processes the playbook stopped.
python -m rollout &
app=$!
trap 'kill -TERM "$app"' TERM INT
wait "$app"
