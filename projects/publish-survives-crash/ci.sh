# ci-tools: node=22
# The kill test needs the running demo, so it runs against a container of the production image.
npm ci --no-audit --no-fund
npm run typecheck
tag="projects-ci-publish:${GITHUB_RUN_ID:-local}-$$"
trap 'docker ps -aq --filter "ancestor=$tag" | xargs -r docker rm -fv >/dev/null 2>&1; docker rmi "$tag" >/dev/null 2>&1 || true' EXIT
docker build -q -t "$tag" .
ci_container 8080 "node -e 'fetch(\"http://127.0.0.1:8080/\").then(r=>process.exit(r.ok?0:1),()=>process.exit(1))'" \
  --init --memory 768m -e PORT=8080 "$tag"
BASE="http://127.0.0.1:$CI_PORT" npm test
