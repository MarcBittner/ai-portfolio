# ci-tools:
docker run --rm --label "$label" -v "$PWD:/app" -w /app php:8.3-cli sh -ec 'for f in plugin/*.php theme/*.php docker/*.php; do php -l "$f" >/dev/null; done; php tests/rules_test.php'
tag="projects-ci-build:${GITHUB_RUN_ID:-local}-$$"
docker build -t "$tag" .
ci_container 8080 "curl -fs http://127.0.0.1:8080/health" "$tag"
python3 tests/e2e.py "http://127.0.0.1:$CI_PORT"
docker ps -aq --filter "label=$label" | xargs -r docker rm -fv >/dev/null
docker rmi "$tag" >/dev/null
