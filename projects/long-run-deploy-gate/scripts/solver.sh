#!/bin/bash
# Stand-in for a solver: writes a heartbeat and each signal it receives, and never exits by itself.
: > "$1"
trap 'echo "SIGINT $(date +%s.%N)" >> "$1"' INT
trap 'echo "SIGTERM $(date +%s.%N)" >> "$1"' TERM
while :; do date +%s.%N >> "$1.hb"; sleep 0.05; done
