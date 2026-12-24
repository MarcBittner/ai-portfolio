# ci-tools:
# The image installs from the lock file and seeds WordPress; the rules run on its vendor tree, then the live API.
tag="projects-ci-build:${GITHUB_RUN_ID:-local}-$$"
docker build -q -t "$tag" .
docker run --rm --label "$label" -v "$PWD:/src:ro" "$tag" sh -ec '
  mkdir -p /tmp/p && cp -a /src/tests /src/data /src/web /tmp/p/ && cp -a /srv/vendor /tmp/p/
  find /tmp/p/web /tmp/p/data -name "*.php" -not -path "*/sqlite-database-integration/*" -exec php -l {} \; >/dev/null
  php /tmp/p/tests/checks_test.php'
ci_container 8080 "curl -fs http://127.0.0.1:8080/health" "$tag"
python3 tests/e2e.py "http://127.0.0.1:$CI_PORT"
docker rm -f $(docker ps -aq --filter "label=$label") >/dev/null
docker rmi "$tag" >/dev/null
