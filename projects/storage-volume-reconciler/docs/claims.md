# Claims

- "The empty systems get five volumes." | internal/vrec/cluster.go:69 | eval output line: empty cluster plans one create per claim
- "The plan is a fresh comparison." | internal/vrec/cluster.go:205 | live demo plan after each drift button
- "The simulated systems refuse some requests." | internal/vrec/driver.go:120 | read the code; go test ./...
- "Orphans are kept on apply." | internal/vrec/cluster.go:285 | live demo: plain Reconcile skipped, prune removed old-experiment
- "A fix is an edit to the list." | internal/vrec/cluster.go:325 | local run: patch then apply

- "One test and the eval command fail today." | internal/vrec/eval.go:63 | go test ./... and go run ./cmd/vrec eval: one step FAIL

- "The page can stop updating after Leave an orphan volume, until the orphan is pruned, and after the larger quota from step 4 is applied." | cmd/vrec/web/index.html:63 | second reader ran the page script against the API: error on a null patch list

## Not run
- `git clone`: the command after it was run from a sparse checkout.

## Pictures
pending

## Unsure
none
