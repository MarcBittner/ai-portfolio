#!/usr/bin/env bash
# Lets one Kafka broker go at a time, and only while every replica is in sync.
#
#   gate.sh wait                 returns once all brokers are healthy and in sync
#   gate.sh hold -- <command>    runs the command behind a closed disruption budget and opens the
#                                budget for one eviction each time the cluster is in sync again
#
# Needs kubectl with get and patch on the budget, and kafka-topics.sh.
# If Argo CD, Flux or an operator owns the budget, pause that first, or it will undo the patches.
set -euo pipefail

BOOTSTRAP=${BOOTSTRAP:?set BOOTSTRAP to host:port of a broker}
NAMESPACE=${NAMESPACE:-kafka}
PDB=${PDB:-kafka}
POLL=${POLL:-5}
TOPICS_TIMEOUT=${TOPICS_TIMEOUT:-60}

say() { printf '%s gate: %s\n' "$(date -u +%T)" "$*" >&2; }

budget() { kubectl -n "$NAMESPACE" get pdb "$PDB" -o "jsonpath=$1"; }

patch() { kubectl -n "$NAMESPACE" patch pdb "$PDB" --type merge -p "$1" >/dev/null; }

# minAvailable works for every kind of pod owner; maxUnavailable needs one with a scale subresource.
keep() { patch "{\"spec\":{\"minAvailable\":$1,\"maxUnavailable\":null}}"; }

# An error or a timeout counts as "not in sync": the gate never opens on a missing answer.
in_sync() {
  local healthy lagging
  healthy=$(budget '{.status.currentHealthy}') || return 1
  [ "$healthy" = "$BROKERS" ] || return 1
  lagging=$(timeout "$TOPICS_TIMEOUT" kafka-topics.sh --bootstrap-server "$BOOTSTRAP" --describe \
    --under-replicated-partitions) || return 1
  [ -z "$lagging" ]
}

# True once the budget controller has seen the open gate and has used up its one eviction.
taken() {
  local seen generation observed allowed
  seen=$(budget '{.metadata.generation} {.status.observedGeneration} {.status.disruptionsAllowed}') || return 1
  read -r generation observed allowed <<<"$seen"
  [ "$generation" = "$observed" ] && [ "${allowed:-0}" = 0 ]
}

BROKERS=$(budget '{.status.expectedPods}')
[ "${BROKERS:-0}" -gt 1 ] || { say "budget $PDB covers ${BROKERS:-0} pods, expected the brokers"; exit 2; }

case "${1:-}" in
  wait)
    until in_sync; do sleep "$POLL"; done
    say "all $BROKERS brokers are in sync"
    ;;
  hold)
    shift
    [ "${1:-}" = -- ] && shift
    [ $# -gt 0 ] || { say "no command given"; exit 2; }
    min=$(budget '{.spec.minAvailable}')
    max=$(budget '{.spec.maxUnavailable}')
    quote() { case "$1" in '') echo null ;; *%) echo "\"$1\"" ;; *) echo "$1" ;; esac; }
    original="{\"spec\":{\"minAvailable\":$(quote "$min"),\"maxUnavailable\":$(quote "$max")}}"

    keep "$BROKERS"
    say "closed"
    trap 'say "stopped early, the budget stays closed. Restore it with: kubectl -n $NAMESPACE patch pdb $PDB --type merge -p '"'"'$original'"'"'"' EXIT
    "$@" &
    job=$!
    while kill -0 "$job" 2>/dev/null; do
      if in_sync; then
        keep $((BROKERS - 1))
        say "open for one broker"
        until taken || ! kill -0 "$job" 2>/dev/null; do sleep "$(awk "BEGIN{print $POLL/5}")"; done
        keep "$BROKERS"
        say "closed"
      fi
      sleep "$POLL"
    done
    result=0
    wait "$job" || result=$?
    say "command ended with $result, waiting for the last broker"
    until in_sync; do sleep "$POLL"; done
    patch "$original"
    trap - EXIT
    say "all $BROKERS brokers are in sync, budget restored"
    exit "$result"
    ;;
  *)
    say "usage: gate.sh wait | gate.sh hold -- <command>"
    exit 2
    ;;
esac
