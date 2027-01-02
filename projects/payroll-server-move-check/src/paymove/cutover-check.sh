#!/usr/bin/env bash
# Compares the restored practice copy with the old system and sends test messages from it.
# One JSON line per check on stdout. Exit 0 go, 1 go with one open point, 2 no-go.
set -euo pipefail

old="" new="" hosts="" logs="" control="" number=100000 limit=1 die_while_stopped=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --old) old=$2; shift 2 ;;
    --new) new=$2; shift 2 ;;
    --hosts) hosts=$2; shift 2 ;;
    --logs) logs=$2; shift 2 ;;
    --control) control=$2; shift 2 ;;
    --first-number) number=$2; shift 2 ;;
    --limit) limit=$2; shift 2 ;;
    --die-while-stopped) die_while_stopped=1; shift ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
done
for value in "$old" "$new" "$hosts" "$logs" "$control"; do
  [[ -n $value ]] || { echo "usage: $0 --old DB --new DB --hosts FILE --logs DIR --control URL" >&2; exit 2; }
done

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PY=${PYTHON:-python3}
# The whole step may take a few seconds; each message inside it has the shorter --limit.
sql() { timeout 4 "$PY" -S "$here/sqlrun.py" "$new" --old "$old" "$@"; }
send() { timeout 4 "$PY" -S "$here/send.py" "$hosts" "$@"; }

worst=0 # 0 go, 1 open point, 2 no-go
report() { # report <check> <status> <json data>
  printf '{"check":"%s","status":"%s","data":%s}\n' "$1" "$2" "$3"
  case "$2" in
    good) ;;
    open) if ((worst < 1)); then worst=1; fi ;;
    *) worst=2 ;;
  esac
}
unknown() { report "$1" unknown '{}'; }

check_records() {
  local out code=0
  out=$(sql --records) || code=$?
  case $code in
    0) report records good "$out" ;;
    3) report records bad "$out" ;;
    *) unknown records ;;
  esac
}

check_jobs() {
  local rows json day status=good waiting=0 instance job runs_at old_status new_status server problem state
  rows=$(sql jobs.sql --tsv) && json=$(sql jobs.sql) && day=$(sql payment_day.sql) || { unknown jobs; return; }
  # A tab is white space to `read`, which would drop an empty field; \x1f is not.
  while IFS=$'\x1f' read -r instance job runs_at old_status new_status server problem state; do
    [[ -n $instance ]] || continue
    [[ $state == waiting ]] && waiting=$((waiting + 1))
    [[ -z $problem ]] || status=bad
  done <<<"${rows//$'\t'/$'\x1f'}"
  # A job calendar with nothing waiting is not a good answer, it is a list that did not arrive.
  ((waiting > 0)) || status=bad
  report jobs "$status" "{\"waiting\":$waiting,\"payment\":$day,\"list\":$json}"
}

check_servers() {
  local rows json list status=good role places domains db_roles seen=0
  rows=$(sql servers.sql --tsv) && json=$(sql servers.sql) && list=$(sql server_list.sql) || { unknown servers; return; }
  while IFS=$'\t' read -r role places domains db_roles; do
    [[ -n $role ]] || continue
    seen=$((seen + 1))
    ((places >= 2 && domains >= 2)) || status=bad
    if [[ $role == database ]] && ((db_roles < 2)); then status=bad; fi
  done <<<"$rows"
  ((seen > 0)) || status=bad
  report servers "$status" "{\"roles\":$json,\"list\":$list}"
}

quoted() { # a JSON string
  local s=${1//\\/\\\\}
  s=${s//\"/\\\"}
  printf '"%s"' "$s"
}

count() { grep -c -- "$1" "$logs/$2.log" || true; }

messages="" bad=0 timed_out=0 open=0
declare -A first_ok

# One round: every active route sends the test message; then the access logs are read.
round() { # round <stopped server or "">
  local stopped=$1 node name gateway url target answer result old_seen new1 new2 received
  local -A numbers=() answers=() names=() gateways=() urls=() targets=()
  local order=()
  while IFS=$'\t' read -r node name gateway url target; do
    [[ -n $node ]] || continue
    if [[ -z ${numbers[$node]:-} ]]; then
      number=$((number + 1))
      numbers[$node]=$number
      order+=("$node")
      names[$node]=$name gateways[$node]=$gateway urls[$node]=$url targets[$node]=$target
    fi
    answer=$(send "$url" "$limit" "${numbers[$node]}" "$node" "$target") || answer="Timed out"
    # A second active route sends the same message again; keep the worse of the two answers.
    [[ -n ${answers[$node]:-} && ${answers[$node]} != Success ]] || answers[$node]=$answer
  done <<<"$routes"
  for node in "${order[@]}"; do
    local n=${numbers[$node]}
    old_seen=$(count "^msg=$n " old)
    new1=$(count "^msg=$n " new1)
    new2=$(count "^msg=$n " new2)
    received=$(count "^msg=$n received" "$node")
    if [[ ${answers[$node]} == "Timed out" ]]; then result=unknown
    elif ((old_seen > 0)); then result=old_server
    elif ((received > 1)); then result=twice
    elif ((received == 0)) && [[ ${answers[$node]} == Refused ]]; then result=refused
    elif ((received == 0)); then result=no_answer
    elif ((new1 + new2 == 0)); then result=wrong_path
    else result=ok
    fi
    if [[ $result == unknown ]]; then
      timed_out=1
    elif [[ -z $stopped ]]; then
      if [[ $result == ok ]]; then first_ok[$node]=1; else bad=1; fi
    elif [[ $result != ok && -n ${first_ok[$node]:-} ]]; then
      open=1
    fi
    messages+="${messages:+,}{\"number\":$n,\"node\":$(quoted "$node"),\"name\":$(quoted "${names[$node]}")"
    messages+=",\"gateway\":$(quoted "${gateways[$node]}"),\"gateway_url\":$(quoted "${urls[$node]}")"
    messages+=",\"target\":$(quoted "${targets[$node]}"),\"answer\":$(quoted "${answers[$node]}")"
    messages+=",\"old\":$old_seen,\"new1\":$new1,\"new2\":$new2,\"received\":$received"
    messages+=",\"stopped\":$(quoted "$stopped"),\"result\":\"$result\"}"
  done
}

start_stopped() {
  local server
  for server in new1 new2; do send "$control/start/$server" 2 >/dev/null || true; done
}

check_connections() {
  local server status=good
  routes=$(sql routes.sql --tsv) && [[ -n $routes ]] || { unknown connections; return; }
  round ""
  trap start_stopped EXIT
  # Only the new servers are ever stopped. The old one is live: it is left alone and its log is read.
  for server in new1 new2; do
    if [[ $(send "$control/stop/$server" 2) != Success ]]; then unknown connections; return; fi
    if ((die_while_stopped)); then kill -9 $$; fi
    round "$server"
    if [[ $(send "$control/start/$server" 2) != Success ]]; then unknown connections; return; fi
  done
  trap - EXIT
  if ((timed_out)); then status=unknown
  elif ((bad)); then status=bad
  elif ((open)); then status=open
  fi
  report connections "$status" "{\"messages\":[$messages]}"
}

check_records
check_jobs
check_servers
check_connections

case $worst in
  0) result=GO ;;
  1) result=GO_OPEN ;;
  *) result=NO_GO ;;
esac
printf '{"check":"verdict","result":"%s"}\n' "$result"
exit "$worst"
