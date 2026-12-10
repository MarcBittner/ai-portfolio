package fleet

// All customers, instances and telemetry below are made up.
var Instances = []Instance{
	{Name: "northwind", Region: "us-central1", Ring: "general", Version: "6.11.2", Chart: "6.11.2", SLA: 99.9, BadMinutes: 31, Err1h: 0.031, Err5m: 0.042, Err6h: 0.012,
		Overrides: map[string]string{"indexer.resources.limits.memory": "2Gi"}},
	{Name: "bluefin-bank", Region: "us-east4", Ring: "regulated", Version: "6.10.1", Chart: "6.10.1", SLA: 99.95, BadMinutes: 17, Err1h: 0.011, Err5m: 0.013, Err6h: 0.004,
		TFChanges: []string{"google_sql_database_instance max_connections changed outside code (400 -> 100)"}},
	{Name: "aurora-health", Region: "europe-west3", Ring: "regulated", Version: "6.11.2", Chart: "6.11.2", SLA: 99.95, BadMinutes: 9, Err1h: 0.0002, Err5m: 0.0001, Err6h: 0.0003},
	{Name: "kestrel", Region: "us-west1", Ring: "canary", Version: "6.12.0", Chart: "6.12.0", SLA: 99.5, BadMinutes: 12, Err1h: 0.0004, Err5m: 0, Err6h: 0.0009},
	{Name: "juniper", Region: "us-central1", Ring: "general", Version: "6.11.2", Chart: "6.11.2", SLA: 99.9, BadMinutes: 4, Err1h: 0.0002, Err5m: 0.0001, Err6h: 0.0002},
	{Name: "cobalt", Region: "asia-southeast1", Ring: "general", Version: "6.9.4", Chart: "6.11.2", SLA: 99.9, BadMinutes: 9, Err1h: 0.0003, Err5m: 0.0004, Err6h: 0.0003},
	{Name: "meridian", Region: "europe-west1", Ring: "general", Version: "6.11.2", Chart: "6.11.2", SLA: 99.9, BadMinutes: 6, Err1h: 0.0001, Err5m: 0, Err6h: 0.0003},
	{Name: "saltmarsh", Region: "us-east1", Ring: "general", Version: "6.11.2", Chart: "6.11.2", SLA: 99.5, BadMinutes: 3, Err1h: 0, Err5m: 0, Err6h: 0.0001},
}

var Alerts = []Alert{
	{ID: "A-101", Instance: "northwind", Title: "Search errors rising, indexer pods restarting", Evidence: []Evidence{
		{"E1", "kubectl get pods", "indexer-7d9 restarted 14 times in the last hour, last state: OOMKilled"},
		{"E2", "helm diff", "memory limit for indexer hand-set to 2Gi; chart default is 8Gi"},
		{"E3", "audit log", "values changed by hand 2 hours ago, no pull request"},
		{"E4", "metrics", "database connections steady at 38 of 400"},
	}},
	{ID: "A-102", Instance: "bluefin-bank", Title: "5xx on the API, customer reports sign-in failures", Evidence: []Evidence{
		{"E1", "app log", "pq: sorry, too many clients already"},
		{"E2", "Cloud SQL metrics", "connections at max (100 of 100) for 22 minutes"},
		{"E3", "terraform plan", "max_connections is 100 live, 400 in code: changed in the console"},
		{"E4", "kubectl get pods", "all pods Running, no restarts"},
	}},
	{ID: "A-103", Instance: "aurora-health", Title: "Latency spike alert from 40 minutes ago", Evidence: []Evidence{
		{"E1", "metrics", "p99 latency 4.1s for 3 minutes, back to 380ms since"},
		{"E2", "kubectl get events", "one node drained for a scheduled upgrade in that window"},
	}},
}
