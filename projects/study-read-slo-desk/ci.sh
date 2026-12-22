# shellcheck shell=bash
ci_default
docker run --rm -v "$PWD/observability:/w:ro" -w /w --entrypoint promtool prom/prometheus:v3.5.0 test rules rules.test.yml
