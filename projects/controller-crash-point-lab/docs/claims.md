# Claims in the README

- "The page opens on a build with leader election and no fence: 116 of 656 disturbed runs harm a customer." | internal/scenario/samples_test.go:21 | go test ./internal/scenario, and the page in Chromium
- "The grid runs again and 12 bad runs are left, in the **Old cache** column." | internal/scenario/samples_test.go:22 | go test ./internal/scenario, and the page in Chromium
- "A test repeats 1,319 runs on a kube-apiserver with etcd and compares each cell." | internal/lab/envtest_test.go:63 | go test ./internal/lab -v with KUBEBUILDER_ASSETS set: "1319 runs on a real API server"
- "Finished grids stay in memory, at most 40, until others replace them." | internal/web/web.go:29 | read the eviction in grid()
- "Customers, servers and orders are invented, and the hardware is simulated." | internal/metal/metal.go:1 | read
- "One row for each write, one column for each of five faults" | internal/lab/explore.go:90 | go test ./internal/web: cells = writes times faults; the grid in Chromium
- "at most 8 Machines and 3 TenantClusters in a change" | internal/lab/scenario.go:12 | go test ./internal/scenario, and a change of that size in the 256 MB container: 1,371 runs
- "holds a one-server change whose ten writes and harmful cells were worked out on paper." | internal/lab/hand_test.go:49 | go test ./internal/lab
- "tries 40 small random changes with all guards on and expects no harm." | internal/lab/random_test.go:15 | go test ./internal/lab; the same test fails on the controller before its last three corrections
