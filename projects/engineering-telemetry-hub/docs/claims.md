# Claims checked: engineering-telemetry-hub

- "A flaky verdict needs one commit with both a pass and a fail." | internal/hub/analyze.go:122 | go test ./... (TestVerdicts); Try it step 2
- "The limit: results are grouped by commit alone, so a pass in prod and a fail in dev on one commit also counts as flaky." | internal/hub/analyze.go:106 | posted E passed in prod and failed in dev on commit e1: flaky
- "A resent report is not counted twice." | internal/hub/store.go:60 | Try it step 3; go test ./... (TestAPIAgainstPostgres compares the daily totals)
- "A different report under those three is dropped as a duplicate." | internal/hub/store.go:60 | posted test Y under the same service, ci_run and attempt as test X: duplicate true
- "Once the stored run has been purged, sending it again adds to the daily totals again." | internal/hub/store.go:142 | deleted the run row with psql, resent it: daily passed went from 4 to 5
- "A drift needs the three newest samples above the alert line." | internal/hub/analyze.go:290 | two samples of 300 over a flat 100 stayed normal, the third turned it drifting
- "The line is the median of up to 30 older samples plus a band from their spread, with a floor per metric." | internal/hub/analyze.go:273 | read; flat series of 100 gave alert above 120 (the 20 ms floor)
- "With fewer than 13 samples the state is "learning"." | internal/hub/analyze.go:269 | 12 samples: learning; 13th: normal
- "No alert is sent; the table shows the channel." | internal/hub/web/index.html:131 | read the code, there is no outgoing request; step 4 showed the channel
- "Ownership is a file in the repository." | config/config.go:6 | read the embed of ownership.json
- "A report or sample for a service that is not listed there is refused." | internal/hub/model.go:87 | posted service "nobody" as XML, JSON and as a sample: all refused
- "The limit: there is no sign-in, so whoever can reach the server can send data as a listed service." | internal/hub/api.go:240 | posted reports and reset with no credentials
- "raw results older than 30 days (RETENTION_DAYS) are purged each hour." | main.go:139 | read; purge covered by go test, the hourly timer was not waited for
- "the built program exits with code 3 when one is drifting." | main.go:111 | telemetryhub drift after step 4: exit 3

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy with PostgreSQL 16.
- The Docker image and the Kubernetes manifest were not built or applied.

## Pictures
pending

## Unsure
