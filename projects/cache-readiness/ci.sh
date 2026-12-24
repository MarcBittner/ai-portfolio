# ci-tools: node go python
# Go tests and rule tests run in the image's own test stage, against the redis-server
# and promtool it ships. The tour runs against the built image at the same time.
tag="cache-readiness-ci:${GITHUB_RUN_ID:-local}-$$"
docker build -q --target test -t "$tag-test" . >/dev/null
docker run --rm --label "$label" "$tag-test" sh -ec '
  test -z "$(gofmt -l .)" || { gofmt -l .; exit 1; }
  go vet ./...
  cd deploy && promtool check config prometheus.yml && promtool test rules rules_test.yml && cd ..
  CACHECHECK_REQUIRE_REDIS=1 go test -race -count=1 ./...
' >"$scratch/go-test.log" 2>&1 &
tests=$!

docker build -q -t "$tag" . >/dev/null
ci_container 8080 "cachecheck help >/dev/null" --cpus 3 --memory 4g --cap-drop ALL "$tag"
for _ in $(seq 1 90); do curl -sf "http://127.0.0.1:$CI_PORT/health" >/dev/null && break; sleep 1; done
(cd e2e && npm ci --no-audit --no-fund && npx playwright install chromium && export BASE="http://127.0.0.1:$CI_PORT" && node tour.mjs && node verdicts.mjs)

bash infra/check.sh

rc=0
wait "$tests" || rc=$?
cat "$scratch/go-test.log"
docker rm -f $(docker ps -aq --filter "label=$label") >/dev/null
docker rmi "$tag" "$tag-test" >/dev/null
[ "$rc" = 0 ]
