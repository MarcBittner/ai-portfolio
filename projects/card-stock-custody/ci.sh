# Unit and integration tests, then the browser tests against the built app.
ci_default
dotnet publish src/CardCustody.Api -c Release -o "$scratch/app" >/dev/null
port=$((20000 + RANDOM % 20000))
PORT=$port WEB_DIST="$PWD/web/dist" dotnet "$scratch/app/CardCustody.Api.dll" >"$scratch/app.log" 2>&1 &
pid=$!
ready=""
for _ in $(seq 1 60); do curl -fs "http://127.0.0.1:$port/health" >/dev/null && ready=1 && break; sleep 1; done
[ -n "$ready" ] || { cat "$scratch/app.log"; kill "$pid"; return 1; }
result=0
(cd web && BASE_URL="http://127.0.0.1:$port" npm run e2e) || result=1
kill "$pid"
return "$result"
