#!/usr/bin/env bash
# Test projects by what they contain: scripts/ci/run-project.sh <project> [<project> ...]
#
# Steps come from the manifest in the project root (pyproject.toml, package.json, go.mod,
# Cargo.toml, composer.json, Gemfile, build.gradle, tests/*/*.csproj). A project that needs
# something else has projects/<p>/ci.sh, run from the project directory with the ci_* functions
# below; `ci_default` runs the usual steps. `# ci-tools: node java` in ci.sh adds toolchains.
# projects/<p>/ci-services lists databases to start, one per line: postgres, mongo or redis.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
scratch=${RUNNER_TEMP:-$(mktemp -d)}
export label="${label:-projects-ci=${GITHUB_RUN_ID:-local}-${RUNNER_NAME:-$$}}"

ci_python() { # ci_python [extras]
  # The venv path stays neutral: some projects assert their environment has no test/eval names.
  rm -rf "$scratch/v"
  python3 -m venv "$scratch/v"
  # shellcheck disable=SC1091
  . "$scratch/v/bin/activate"
  pip install -q --disable-pip-version-check -e ".[${1:-dev}]"
  ruff check src tests
  pytest -q
  deactivate
}

has_script() { node -e 'process.exit((require("./package.json").scripts||{})[process.argv[1]]?0:1)' "$1"; }

ci_node() {
  local run="npm run" test="npm test" s
  if [ ! -f package-lock.json ] && { [ -f bun.lock ] || [ -f bun.lockb ]; }; then
    run="bun run" test="bun run test"
    bun install --frozen-lockfile
  elif [ -f package-lock.json ]; then
    npm ci --no-audit --no-fund
  else
    npm install --no-audit --no-fund --no-package-lock
  fi
  if [ -f prisma/schema.prisma ]; then npx prisma generate; fi
  if grep -qE '"(@playwright/test|playwright)"' package.json; then npx playwright install chromium; fi
  if has_script typecheck; then $run typecheck; fi
  for s in build build:web web:build; do
    if has_script "$s"; then $run "$s"; break; fi
  done
  # Vitest's 5 s a test is too little when the runner is full; a limit the project sets itself stays.
  if [[ $test == "npm test" ]] && node -e 'process.exit(/(^|&& *)vitest( run)?( --?[^&|;]*)?$/.test((require("./package.json").scripts||{}).test||"")?0:1)' &&
    ! grep -qs testTimeout package.json vite.config.* vitest.config.*; then test="npm test -- --testTimeout=30000 --hookTimeout=60000"; fi
  if has_script test; then $test; fi
  if has_script eval; then $run eval; fi
}

ci_go() {
  local bad d
  bad=$(gofmt -l .)
  if [ -n "$bad" ]; then echo "::error::gofmt: $bad"; return 1; fi
  go vet ./...
  go test -race ./...
  for d in . cmd/*; do
    if grep -qsE '(case|==) *"eval"|"eval":' "$d"/*.go; then go run "./$d" eval; fi
  done
}

ci_rust() { cargo test --release; }

ci_php() {
  # A self-hosted runner can keep an expired GitHub login in ~/.composer/auth.json.
  export COMPOSER_CACHE_DIR="${COMPOSER_CACHE_DIR:-$HOME/.composer/cache}" COMPOSER_HOME="$scratch/composer"
  composer install --no-interaction --prefer-dist
  vendor/bin/phpunit
}

ci_ruby() { # ci_ruby [command], in the ruby image named by .ruby-version (default 3.3)
  local v gems image default="bundle exec rake test"
  v=$(sed 's/^ruby-//' .ruby-version 2>/dev/null | head -1 || true)
  v=${v:-3.3}
  gems="$HOME/.cache/projects-ci-gems-$v"
  mkdir -p "$gems"
  image="ruby:$v"
  if [ -f db/structure.sql ]; then
    image="projects-ci-ruby-pg:$v"
    printf 'FROM ruby:%s\nRUN if grep -q bullseye /etc/os-release; then printf "deb http://archive.debian.org/debian bullseye main\\n" >/etc/apt/sources.list; fi; apt-get -o Acquire::Check-Valid-Until=false update -qq && apt-get install -y -qq --no-install-recommends postgresql-client && rm -rf /var/lib/apt/lists/*\n' "$v" | docker build -q -t "$image" - >/dev/null
  fi
  if [ -x bin/rails ]; then default="bin/rails test"; fi
  docker run --rm --label "$label" --network host --user "$(id -u):$(id -g)" \
    -e HOME=/tmp -e BUNDLE_PATH=/gems -e RAILS_ENV=test -e DATABASE_URL -e REDIS_URL -e MONGO_URL \
    -v "$gems:/gems" -v "$PWD:/app" -w /app "$image" \
    sh -ec "bundle install -j4 --quiet; ${1:-$default}"
}

ci_gradle() { gradle --no-daemon test; }

ci_dotnet() {
  local p
  for p in src/*/*.csproj; do
    if grep -q 'Microsoft.NET.Sdk.Web' "$p"; then dotnet build "$(dirname "$p")" -c Release -warnaserror; fi
  done
  for p in tests/*/*.csproj; do dotnet test "$(dirname "$p")"; done
}

ci_image() { # the production image builds
  local tag="projects-ci-build:${GITHUB_RUN_ID:-local}-$$"
  docker build -t "$tag" .
  docker rmi "$tag" >/dev/null
}

ci_container() { # ci_container <port> <health command> <docker run args...>; sets CI_PORT
  local port=$1 health=$2 id
  shift 2
  id=$(docker run -d --label "$label" -p "127.0.0.1::$port" "$@")
  for _ in $(seq 1 120); do
    if docker exec "$id" sh -c "$health" >/dev/null 2>&1; then
      CI_PORT=$(docker port "$id" "$port/tcp" | head -1 | sed 's/.*://')
      return 0
    fi
    sleep 1
  done
  docker logs --tail 40 "$id"
  echo "::error::container did not become healthy: $*"
  return 1
}

ci_service() {
  case "$1" in
    postgres)
      ci_container 5432 "pg_isready -h 127.0.0.1 -U postgres -d app" \
        -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=app "${2:-postgres:17}"
      export DATABASE_URL="postgres://postgres:postgres@127.0.0.1:$CI_PORT/app" ;;
    mongo)
      ci_container 27017 "mongosh --quiet --eval 'db.adminCommand(\"ping\").ok' | grep -q 1" "${2:-mongo:7}"
      export MONGO_URL="mongodb://127.0.0.1:$CI_PORT/app" ;;
    redis)
      ci_container 6379 "redis-cli ping | grep -q PONG" "${2:-redis:7}"
      export REDIS_URL="redis://127.0.0.1:$CI_PORT/0" ;;
    *) echo "::error::unknown service: $1"; return 1 ;;
  esac
}

ci_default() {
  local ran="" d svc
  if [ -f ci-services ]; then
    while read -r svc _; do
      case "$svc" in "" | \#*) ;; *) ci_service "$svc" </dev/null ;; esac
    done <ci-services
  fi
  if [ -f pyproject.toml ]; then ci_python; ran=1; fi
  if [ -f go.mod ]; then ci_go; ran=1; fi
  if [ -f package.json ]; then ci_node; ran=1; else
    for d in web frontend ui; do
      if [ -f "$d/package.json" ]; then
        cd "$d"; ci_node; cd ..
        ran=1
      fi
    done
  fi
  if [ -f Cargo.toml ]; then ci_rust; ran=1; fi
  if [ -f composer.json ]; then ci_php; ran=1; fi
  if [ -f Gemfile ]; then ci_ruby; ran=1; fi
  if [ -f build.gradle ] || [ -f build.gradle.kts ]; then ci_gradle; ran=1; fi
  if compgen -G 'tests/*/*.csproj' >/dev/null; then ci_dotnet; ran=1; fi
  if [ -z "$ran" ]; then echo "::error::nothing to test: add a manifest or ci.sh"; return 1; fi
}

if [ "${1:-}" = --one ]; then
  cd "$root/projects/$2"
  # shellcheck disable=SC1091
  if [ -f ci.sh ]; then . ./ci.sh; else ci_default; fi
  exit 0
fi

cleanup() { docker ps -aq --filter "label=$label" | xargs -r docker rm -fv >/dev/null 2>&1 || true; }
trap cleanup EXIT

failed=""
for p in "$@"; do
  echo "::group::$p"
  start=$SECONDS
  # A child process, so that `set -e` still applies inside it.
  if timeout -k 20 "${CI_PROJECT_TIMEOUT:-900}" bash "$here/run-project.sh" --one "$p"; then result=pass; else result=FAIL; failed="$failed $p"; fi
  cleanup
  echo "::endgroup::"
  echo "$result $p $((SECONDS - start))s"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then echo "- $result $p $((SECONDS - start))s" >>"$GITHUB_STEP_SUMMARY"; fi
done
if [ -n "$failed" ]; then
  echo "::error::failed:$failed"
  exit 1
fi
