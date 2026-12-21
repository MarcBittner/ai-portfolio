package dag

func Samples() []Spec {
	return []Spec{
		{Name: "checkout-api", Parallelism: 5, Tasks: []Task{
			{Name: "build", Kind: "build", Secs: 420, Image: "registry.local/checkout-api:1.42.0"},
			{Name: "unit-tests", Kind: "test", Deps: []string{"build"}, Secs: 300, Items: 4, Retries: 1, TimeoutSecs: 600},
			{Name: "image-scan", Kind: "scan", Deps: []string{"unit-tests"}, Secs: 180},
			{Name: "package", Kind: "package", Deps: []string{"image-scan", "unit-tests"}, Secs: 120},
			{Name: "deploy-canary", Kind: "deploy", Deps: []string{"package"}, Secs: 150, TimeoutSecs: 600},
			{Name: "promote", Kind: "deploy", Deps: []string{"deploy-canary"}, Secs: 240, TimeoutSecs: 900},
		}},
		{Name: "ledger-worker", Parallelism: 2, Tasks: []Task{
			{Name: "build", Kind: "build", Secs: 200, Image: "registry.local/ledger-worker:latest"},
			{Name: "integration", Kind: "test", Deps: []string{"build", "deploy-staging"}, Secs: 240, Items: 2},
			{Name: "deploy-staging", Kind: "deploy", Deps: []string{"integration"}, Secs: 120, Retries: 2},
			{Name: "promote", Kind: "deploy", Deps: []string{"integration", "ghost-gate"}, Secs: 200, TimeoutSecs: 600},
		}},
		{Name: "fleet-agent", Parallelism: 6, Tasks: []Task{
			{Name: "build", Kind: "build", Secs: 90, Cached: true, Image: "registry.local/fleet-agent@sha256:9f2c"},
			{Name: "unit-tests", Kind: "test", Deps: []string{"build"}, Secs: 70, Items: 6, Retries: 2, TimeoutSecs: 300},
			{Name: "image-scan", Kind: "scan", Deps: []string{"build"}, Secs: 110},
			{Name: "deploy-canary", Kind: "deploy", Deps: []string{"unit-tests", "image-scan"}, Secs: 100, TimeoutSecs: 300},
		}},
	}
}
