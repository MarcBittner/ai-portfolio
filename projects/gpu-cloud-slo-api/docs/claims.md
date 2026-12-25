# Claims checked: gpu-cloud-slo-api

- "A warning is recommended by what followed it, not by how severe it sounds." | eval.go:86 | go test ./... (TestRecommendedKeepsPredictiveSignalsOnly); Power supply redundancy lost shows 0 %
- "It qualifies when half or more of its firings, as a rounded percentage, overlap a failure of the same kind on the same machine, or end less than an hour before one." | eval.go:68 | read SignalStats
- "A burn page needs a long window and a short window to burn together." | eval.go:206 | go test ./... (TestBurnRateNeedsBothWindows)
- "The pairs are 1 hour with 5 minutes, and 6 hours with 30 minutes." | eval.go:208 | read: 12 and 1, 72 and 6 five-minute steps
- "For one group and one card, burn pages less than an hour apart are merged into one." | eval.go:213 | read burnPages
- "Paging is judged per group of eight machines." | eval.go:188 | read burnPages over one pool; perPool is 8
- "The server stores no settings, so two definitions can be compared side by side." | api.go:30 | each request parses its own query string
- "A reload of the page goes back to counting each warning." | static/index.html:87 | read: chosen starts as null
- "Paging on budget burn sends 252 pages, 200 of them with no user impact." | eval.go:188 | step 1 in the app
- "burn paging drops to 46 pages, none without impact." | eval.go:188 | step 2 in the app
- "It counts 48 of 55 failures as paged, down from 54." | eval.go:233 | steps 1 and 2 in the app
- "It was followed by user impact 1 % of the time." | eval.go:54 | step 3, signals table
- "55 failures of which 3 get no warning by design." | sim.go:89 | read Simulate
- "The 55 failures, and any warnings found around each" | sim.go:89 | Diagnose table
- "On /api/v1/reliability, signals=nope or target_gpu=100, sent alone, gets a 400." | api.go:41 | curl signals=nope, target_gpu=100, fast_burn=NaN: 400
- "A misspelled parameter name is ignored." | api.go:30 | curl bogus=1: 200
- "there is no sign-in, and nothing about a visitor is stored." | api.go:142 | read the handlers: GET only, no state written

- "burn paging drops to 46 pages, none without impact. It counts 48 of 55 failures as paged, down from 54." | eval.go:233 | steps 1 and 2 in the app
- "Diagnose | The 55 failures, and any warnings found around each" | sim.go:89 | Diagnose table

- "The cards read within budget, and burn paging drops to 46 pages, none without impact." | eval.go:233 | step 2 in the app
- "Data: 32 nodes, five-minute steps, and 55 failures of which 3 get no warning by design." | sim.go:89 | read Simulate

## Not run
- The live address: this session's network does not allow the host. Try it steps 1 to 5 were run on a local copy.
- The Docker image was not built. The alert rules were not loaded into Prometheus.

## Pictures
pending

## Unsure
