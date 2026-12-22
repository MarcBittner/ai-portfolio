package main

// Call is one line of the cloud audit log, summed per action and resource over 90 days.
type Call struct {
	Action   string `json:"action"`
	Resource string `json:"resource"`
	Count    int    `json:"count"`
	LastDays int    `json:"lastSeenDaysAgo"`
}

type Secret struct {
	Name    string `json:"name"`
	What    string `json:"what"`
	AgeDays int    `json:"ageDays"`
}

type Pipeline struct {
	ID      string   `json:"id"`
	Name    string   `json:"name"`
	What    string   `json:"what"`
	Cloud   string   `json:"cloud"`
	Repo    string   `json:"repo"`
	Env     string   `json:"environment"`
	Key     Secret   `json:"cloudKey"`
	Grant   string   `json:"keyCanDo"`
	Secrets []Secret `json:"otherSecrets"`
	Calls   []Call   `json:"calls"`
}

const (
	org        = "brokerage-platform"
	account    = "111122223333"
	gcpProject = "listings-prod"
	issuer     = "https://token.actions.githubusercontent.com"
)

func arn(svc, rest string) string { return "arn:aws:" + svc + ":us-west-2:" + account + ":" + rest }

var pipelines = []Pipeline{
	{
		ID: "closing-docs", Name: "Closing documents API", What: "Deploys the service agents use to upload and sign closing files.",
		Cloud: "AWS", Repo: org + "/closing-docs-api", Env: "production",
		Key:   Secret{"AWS_SECRET_ACCESS_KEY", "Long-lived IAM user key", 1127},
		Grant: "AdministratorAccess: every action on every resource",
		Secrets: []Secret{
			{"ESIGN_API_KEY", "E-signature provider key", 611},
			{"DOCS_DB_PASSWORD", "Transaction database password", 894},
		},
		Calls: []Call{
			{"ecr:PutImage", arn("ecr", "repository/closing-docs-api"), 212, 1},
			{"ecs:UpdateService", arn("ecs", "service/prod/closing-docs-api"), 208, 1},
			{"ecs:DescribeServices", arn("ecs", "service/prod/closing-docs-api"), 1630, 1},
			{"s3:PutObject", "arn:aws:s3:::closing-docs-templates/forms/*", 96, 3},
			{"kms:Decrypt", arn("kms", "key/docs-signing"), 208, 1},
			{"rds:CreateDBSnapshot", arn("rds", "db:transactions"), 1, 74},
		},
	},
	{
		ID: "commission", Name: "Commission statements", What: "Builds the monthly commission statements brokers download.",
		Cloud: "AWS", Repo: org + "/commission-statements", Env: "production",
		Key:     Secret{"AWS_SECRET_ACCESS_KEY", "Long-lived IAM user key", 702},
		Grant:   "s3:* and dynamodb:* on every resource",
		Secrets: []Secret{{"PAYOUT_API_TOKEN", "Payout provider token", 455}},
		Calls: []Call{
			{"dynamodb:Query", arn("dynamodb", "table/commissions"), 5400, 2},
			{"s3:PutObject", "arn:aws:s3:::broker-statements/monthly/*", 890, 12},
			{"s3:GetObject", "arn:aws:s3:::broker-statements/monthly/*", 120, 12},
			{"ses:SendEmail", arn("ses", "identity/statements.example.com"), 880, 12},
		},
	},
	{
		ID: "listing-search", Name: "Listing search indexer", What: "Refreshes the search index of properties under contract.",
		Cloud: "GCP", Repo: org + "/listing-indexer", Env: "production",
		Key:     Secret{"GCP_SA_KEY_JSON", "Service account key file", 533},
		Grant:   "roles/editor on the whole project",
		Secrets: []Secret{{"MLS_FEED_PASSWORD", "Listing feed password", 980}},
		Calls: []Call{
			{"run.services.update", "projects/" + gcpProject + "/locations/us-west1/services/listing-indexer", 64, 2},
			{"run.services.get", "projects/" + gcpProject + "/locations/us-west1/services/listing-indexer", 310, 2},
			{"storage.objects.create", "projects/_/buckets/listing-feed/objects/*", 2700, 1},
			{"pubsub.topics.publish", "projects/" + gcpProject + "/topics/reindex", 2700, 1},
		},
	},
}

func find(id string) *Pipeline {
	for i := range pipelines {
		if pipelines[i].ID == id {
			return &pipelines[i]
		}
	}
	return nil
}
