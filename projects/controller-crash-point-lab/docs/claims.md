# Claims in the README

- "The page opens on a build with leader election and no fence: 116 of 656 disturbed runs harm a customer." | internal/scenario/samples_test.go:21 | go test ./internal/scenario, and the page in Chromium
- "The grid runs again and 12 bad runs are left, in the **Old cache** column." | internal/scenario/samples_test.go:22 | go test ./internal/scenario, and the page in Chromium
- "A test repeats 1,319 runs on a kube-apiserver with etcd and compares each cell." | internal/lab/envtest_test.go:63 | go test ./internal/lab -v with KUBEBUILDER_ASSETS set: "1319 runs on a real API server"
- "Finished grids stay in memory, at most 40, until others replace them." | internal/web/web.go:29 | read the eviction in grid()
- "Customers, servers and orders are invented, and the hardware is simulated." | internal/metal/metal.go:1 | read
