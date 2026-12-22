package main

import (
	"fmt"
	"strings"
)

const (
	stPending  = "not started"
	stReview   = "waiting for owner"
	stPerson   = "needs a person"
	stCurrent  = "already on v3"
	stApproved = "approved"
	stLive     = "live"
	stRolled   = "rolled back"
	stSentBack = "sent back"
)

type Service struct {
	Name    string   `json:"name"`
	Team    string   `json:"team"`
	Tier    int      `json:"tier"`
	P99ms   int      `json:"p99ms"`
	Kind    string   `json:"-"`
	Before  string   `json:"-"`
	After   string   `json:"-"`
	Status  string   `json:"status"`
	Note    string   `json:"note"`
	Checks  []Check  `json:"-"`
	Token   *Claims  `json:"-"`
	Rollout []Stage  `json:"-"`
	Flags   []string `json:"-"`
}

var teams = []string{"billing", "messaging", "voice", "identity", "search", "analytics", "notifications", "media"}

var nouns = []string{"ledger", "router", "webhook", "quota", "session", "export", "digest", "invoice", "template", "carrier", "consent", "lookup", "schedule", "usage", "recording", "profile", "catalog", "ingest", "replay", "receipt", "balance", "number", "transcript", "audit", "gateway", "queue", "report"}

// Order matters only for reproducibility: the same name always gets the same code shape.
var mix = []struct {
	kind string
	n    int
}{{"context", 120}, {"default", 40}, {"thread", 30}, {"slow", 12}, {"retry", 7}, {"current", 5}}

func newFleet() []*Service {
	var kinds []string
	for _, m := range mix {
		for i := 0; i < m.n; i++ {
			kinds = append(kinds, m.kind)
		}
	}
	total := len(kinds)
	out := make([]*Service, total)
	for i := 0; i < total; i++ {
		kind := kinds[(i*89)%total]
		team := teams[i%len(teams)]
		name := fmt.Sprintf("%s-%s", team, nouns[i%len(nouns)])
		p99 := 180 + (i*37)%700
		if kind == "slow" {
			p99 = 6500 + (i*131)%2500
		}
		s := &Service{Name: name, Team: team, Tier: 1 + i%3, P99ms: p99, Kind: kind, Status: stPending}
		s.Before = source(s, kind)
		out[i] = s
	}
	return out
}

func source(s *Service, kind string) string {
	pkg := strings.ReplaceAll(s.Name, "-", "")
	ctor := "httpkit.New(httpkit.Timeout(httpkit.Seconds(10)))"
	switch kind {
	case "default", "slow", "thread":
		ctor = "httpkit.New()"
	case "retry":
		ctor = "httpkit.New(httpkit.RetryForever())"
	}
	head := fmt.Sprintf("package %s\n\nimport (\n\t\"context\"\n\n\t\"example.internal/httpkit\"\n)\n\nconst base = \"http://%s.upstream/v1/\"\n\nvar client = %s\n\n", pkg, s.Name, ctor)
	switch kind {
	case "thread":
		head = strings.Replace(head, "\t\"context\"\n\n", "", 1)
		return head + "func lookup(id string) (string, error) {\n\treturn client.Get(base + id)\n}\n\n// Handle serves one request.\nfunc Handle(id string) (string, error) {\n\treturn lookup(id)\n}\n"
	case "current":
		return head + "func Fetch(ctx context.Context, id string) (string, error) {\n\treturn client.Get(ctx, base+id)\n}\n"
	default:
		return head + "func Fetch(ctx context.Context, id string) (string, error) {\n\treturn client.Get(base + id)\n}\n"
	}
}
