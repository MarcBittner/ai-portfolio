package gate_test

import (
	"context"
	"slices"
	"strings"
	"testing"

	assets "blastgate"
	"blastgate/internal/gate"
)

func read(t *testing.T, name string) []byte {
	t.Helper()
	b, err := assets.FS.ReadFile(name)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func eval(t *testing.T, plan string, ex ...gate.Exception) gate.Result {
	t.Helper()
	g, err := gate.New(read(t, "policy/gate.rego"))
	if err != nil {
		t.Fatal(err)
	}
	res, err := g.Evaluate(context.Background(), read(t, "plans/"+plan+".json"), read(t, "plans/base.json"), ex)
	if err != nil {
		t.Fatal(err)
	}
	return res
}

func rules(res gate.Result) []string {
	var out []string
	for _, f := range res.Findings {
		out = append(out, f.Rule)
	}
	slices.Sort(out)
	return slices.Compact(out)
}

func added(res gate.Result, id string) []string {
	for _, e := range res.Entries {
		if e.ID == id {
			return e.Added
		}
	}
	return nil
}

func TestVerdictPerPullRequest(t *testing.T) {
	for plan, want := range map[string]struct {
		verdict string
		rules   []string
	}{
		"base":              {"pass", nil},
		"dashboard":         {"pass", nil},
		"ci-debug":          {"block", []string{"BR-01", "IAM-03"}},
		"ci-debug-fix":      {"pass", nil},
		"gcp-analytics":     {"block", []string{"BR-01", "IAM-01", "IAM-02", "IAM-04", "IAM-05"}},
		"gcp-analytics-fix": {"pass", nil},
		"eks-debug":         {"block", []string{"LOG-01", "NET-01"}},
		"eks-debug-fix":     {"pass", nil},
	} {
		res := eval(t, plan)
		if res.Verdict != want.verdict || !slices.Equal(rules(res), want.rules) {
			t.Errorf("%s: got %s %v, want %s %v", plan, res.Verdict, rules(res), want.verdict, want.rules)
		}
	}
}

func TestReleaseJobGainsSigningKey(t *testing.T) {
	got := added(eval(t, "ci-debug"), "aws:ci-release")
	for _, jewel := range []string{"signing key alias/report-signing", "secret feed/signer-key", "bucket acme-feed-tfstate"} {
		if !slices.Contains(got, jewel) {
			t.Errorf("release job should newly reach %q, got %v", jewel, got)
		}
	}
}

func TestPathsCrossCloudsAndIdentities(t *testing.T) {
	res := eval(t, "gcp-analytics")
	if got := added(res, "gcp:analytics@acme-feed.iam.gserviceaccount.com"); !slices.Contains(got, "bucket acme-feed-tfstate") || !slices.Contains(got, "GCP secret partner-settlement-key") {
		t.Errorf("analytics should reach the AWS state bucket and the GCP secret, got %v", got)
	}
	if got := added(res, "any-google"); !slices.Contains(got, "bucket acme-feed-tfstate") {
		t.Errorf("any Google account should reach the state bucket, got %v", got)
	}
}

func TestExceptions(t *testing.T) {
	ok := func(rule, resource string) gate.Exception {
		return gate.Exception{Rule: rule, Resource: resource, Owner: "a.lee", Reason: "incident debugging window", Days: 3}
	}
	net, log := ok("NET-01", "aws_eks_cluster.feed"), ok("LOG-01", "aws_eks_cluster.feed")
	if res := eval(t, "eks-debug", net, log); res.Verdict != "pass with exceptions" {
		t.Fatalf("got %s", res.Verdict)
	}
	for name, bad := range map[string]gate.Exception{
		"owner": {Rule: "NET-01", Resource: "aws_eks_cluster.feed", Reason: net.Reason, Days: 3},
		"days":  {Rule: "NET-01", Resource: "aws_eks_cluster.feed", Owner: "a.lee", Reason: net.Reason, Days: 90},
		"short": {Rule: "NET-01", Resource: "aws_eks_cluster.feed", Owner: "a.lee", Reason: "because", Days: 3},
	} {
		if res := eval(t, "eks-debug", bad, log); res.Verdict != "block" {
			t.Errorf("%s: a bad exception passed", name)
		}
	}
	res := eval(t, "ci-debug", ok("BR-01", "aws:ci-release"))
	for _, f := range res.Findings {
		if f.Rule == "BR-01" && (f.WaivedBy != "" || !strings.Contains(f.Refused, "critical")) {
			t.Errorf("critical finding was waivable: %+v", f)
		}
	}
}

func TestUnknownPolicyBlocks(t *testing.T) {
	g, _ := gate.New(read(t, "policy/gate.rego"))
	plan := `{"resource_changes":[{"address":"aws_iam_role.x","type":"aws_iam_role","change":{"after":{"name":"x"},"after_unknown":{"assume_role_policy":true}}}]}`
	res, err := g.Evaluate(context.Background(), []byte(plan), nil, nil)
	if err != nil {
		t.Fatal(err)
	}
	if res.Verdict != "block" || !slices.Equal(rules(res), []string{"UNK-01"}) {
		t.Fatalf("got %s %v", res.Verdict, rules(res))
	}
}

func TestRejectsNonPlan(t *testing.T) {
	g, _ := gate.New(read(t, "policy/gate.rego"))
	for _, bad := range []string{"", "not json", "{}"} {
		if _, err := g.Evaluate(context.Background(), []byte(bad), nil, nil); err == nil {
			t.Errorf("%q was accepted", bad)
		}
	}
}
