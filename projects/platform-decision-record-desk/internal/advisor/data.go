package advisor

type Criterion struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	Help string `json:"help"`
}

type Stack struct {
	Language  string `json:"language"`
	API       string `json:"api"`
	Messaging string `json:"messaging"`
	Auth      string `json:"auth"`
	Deploy    string `json:"deploy"`
	PHIAudit  bool   `json:"phiAudit"`
	Contract  bool   `json:"contractTests"`
}

type Option struct {
	ID     string         `json:"id"`
	Name   string         `json:"name"`
	Detail string         `json:"detail"`
	Scores map[string]int `json:"scores"`
	Stack  Stack          `json:"stack"`
}

type Scenario struct {
	ID       string   `json:"id"`
	Title    string   `json:"title"`
	Question string   `json:"question"`
	Options  []Option `json:"options"`
}

type Standard struct {
	Field    string   `json:"field"`
	Allowed  []string `json:"allowed"`
	Severity string   `json:"severity"`
	Why      string   `json:"why"`
}

var Criteria = []Criterion{
	{"phi", "Member data containment", "How well member data stays inside one audited boundary."},
	{"fit", "Consistency with existing systems", "How closely it follows the platform the other teams already run."},
	{"speed", "Time to first release", "How soon health plans see the change."},
	{"ops", "Run cost and on-call load", "Lower on-call and infrastructure burden scores higher."},
	{"test", "Testability", "How cheaply the behaviour is proven before release."},
	{"undo", "Reversibility", "How cheaply the decision can be backed out later."},
}

var Standards = []Standard{
	{"language", []string{"Go", "TypeScript", "Java"}, "warn", "Three languages are staffed and on-call ready; others need a hiring and tooling plan."},
	{"api", []string{"REST+OpenAPI"}, "warn", "Partner and internal clients generate code from one OpenAPI contract."},
	{"messaging", []string{"SQS", "none"}, "warn", "One queue technology keeps replay, dead-letter and alarm runbooks shared."},
	{"auth", []string{"OIDC"}, "block", "Every service authenticates callers through the shared identity provider."},
	{"deploy", []string{"container+blue-green"}, "warn", "One rollout path means one rollback procedure."},
	{"phiAudit", []string{"true"}, "block", "Any service that touches member data writes the tamper-evident audit log."},
	{"contractTests", []string{"true"}, "warn", "Consumers are protected by contract tests that run before release."},
}

var Scenarios = []Scenario{
	{
		ID:       "prior-auth-rules",
		Title:    "Where do genetic-test prior-authorization rules run?",
		Question: "Plan policies change monthly. Rules that approve or deny a genetic test are embedded in the policy monolith today. Three teams want to change them independently.",
		Options: []Option{
			{"extend-monolith", "Keep rules in the policy monolith", "Add a rules module and a deploy flag. One database, one release train.",
				map[string]int{"phi": 5, "fit": 5, "speed": 5, "ops": 4, "test": 2, "undo": 2},
				Stack{"Java", "REST+OpenAPI", "none", "OIDC", "container+blue-green", true, true}},
			{"sync-service", "New rules service, synchronous REST", "Own deployable and database. The monolith calls it on every authorization.",
				map[string]int{"phi": 3, "fit": 4, "speed": 3, "ops": 3, "test": 4, "undo": 3},
				Stack{"Go", "REST+OpenAPI", "none", "OIDC", "container+blue-green", true, true}},
			{"event-service", "New rules service, event driven", "Authorization requests flow over a queue. Results are cached and replayed on a policy change.",
				map[string]int{"phi": 2, "fit": 3, "speed": 2, "ops": 2, "test": 4, "undo": 4},
				Stack{"TypeScript", "REST+OpenAPI", "SQS", "OIDC", "container+blue-green", true, false}},
			{"vendor-engine", "Adopt a hosted rules engine", "Rules authored in a vendor console, called over its API.",
				map[string]int{"phi": 1, "fit": 1, "speed": 4, "ops": 5, "test": 2, "undo": 1},
				Stack{"Python", "GraphQL", "Kafka", "API-key", "manual", false, false}},
		},
	},
	{
		ID:       "lab-results-ingest",
		Title:    "How do lab results reach the analytics platform?",
		Question: "Partner labs send results in nightly files today. Analytics wants them within minutes, with every member lookup recorded.",
		Options: []Option{
			{"nightly-batch", "Keep the nightly batch, tune it", "Same file drop, parallel parsing, a minute-level schedule.",
				map[string]int{"phi": 4, "fit": 5, "speed": 5, "ops": 4, "test": 3, "undo": 5},
				Stack{"Java", "REST+OpenAPI", "none", "OIDC", "container+blue-green", true, true}},
			{"queue-pipeline", "Queue-backed ingest pipeline", "Each result is a message. Idempotent handlers, dead-letter queue, replay.",
				map[string]int{"phi": 4, "fit": 4, "speed": 2, "ops": 3, "test": 4, "undo": 3},
				Stack{"Go", "REST+OpenAPI", "SQS", "OIDC", "container+blue-green", true, true}},
			{"stream-platform", "Managed streaming platform", "A streaming cluster with schema registry and consumers per team.",
				map[string]int{"phi": 3, "fit": 1, "speed": 1, "ops": 1, "test": 3, "undo": 2},
				Stack{"Java", "gRPC", "Kafka", "OIDC", "container+blue-green", true, false}},
		},
	},
}

func FindScenario(id string) (Scenario, bool) {
	for _, s := range Scenarios {
		if s.ID == id {
			return s, true
		}
	}
	return Scenario{}, false
}
