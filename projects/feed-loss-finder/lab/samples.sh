#!/bin/sh
# Records the sample captures of the app. Rounds 2 and 3 use the values that the app's change sheet gave for the round before.
# The values used: 2) PKT=1312 SRT_PKT=1128 LATENCY=2420   3) PKT=1312 KBPS=770 BUF=192
set -e
cd "$(dirname "$0")/.."
tunnel="--inner-max 1340 --rate 1000 --delay 45"
fade="--bitrate 500 --loss 2 --outage 5-5.45 --delay 300"
case "$1" in
  1) python3 lab/record.py tunnel-1 $tunnel --pkt 1472 &
     python3 lab/record.py fade-1 $fade --pkt 1200 &
     python3 lab/record.py switch-1 --bitrate 500 --pkt 1200 --switch-loss 25 & ;;
  2) python3 lab/record.py tunnel-2 $tunnel --pkt "$PKT" &
     python3 lab/record.py fade-2 $fade --mode srt --pkt "$SRT_PKT" --latency "$LATENCY" --snap 1600 & ;;
  3) python3 lab/record.py tunnel-3 $tunnel --pkt "$PKT" --bitrate "$KBPS" --bufsize "$BUF" & ;;
esac
wait
