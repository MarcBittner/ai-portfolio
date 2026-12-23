# ci-tools: node
# PHP rules on plain PHP, the auction on node, then the real image: install, health and a rendered article.
docker run --rm --label "$label" -v "$PWD:/app:ro" -w /app php:8.3-cli sh -ec 'for f in $(find plugin theme docker -name "*.php"); do php -l "$f" >/dev/null; done; php tests/slots.test.php'
node --check plugin/slots.js
node --check plugin/blocks/editor.js
node --test tests/auction.test.js
tag="projects-ci-build:${GITHUB_RUN_ID:-local}-$$"
docker build -q -t "$tag" .
ci_container 8080 "curl -fs http://127.0.0.1:8080/health" "$tag"
curl -fs "http://127.0.0.1:$CI_PORT/" | grep -q 'class="asb-slot"'
curl -fs "http://127.0.0.1:$CI_PORT/" | grep -q 'min-height:250px'
test "$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$CI_PORT/wp-login.php")" = 403
docker rm -f $(docker ps -aq --filter "label=$label") >/dev/null
docker rmi "$tag" >/dev/null
