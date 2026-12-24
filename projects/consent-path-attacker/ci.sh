# The searches have a time budget. Side by side and under the race detector they run out of time on any machine,
# so they run one package after another without it; the race detector takes the other packages.
bad=$(gofmt -l .)
if [ -n "$bad" ]; then echo "::error::gofmt: $bad"; return 1; fi
go vet ./...
go test -p 1 ./...
# shellcheck disable=SC2046
go test -race $(go list ./... | grep -v -E '/(cmd/cpa|internal/engine|internal/site)$')
