package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func board() *Board { b := &Board{}; b.Seed(); return b }

func TestDestructivePlanIsHeldAndCorrectedPlanCanRoll(t *testing.T) {
	b := board()
	r, _ := b.release("REL-202")
	if err := b.Check(r.ID, r.Plan); err != nil {
		t.Fatal(err)
	}
	if r.Status != "held" || len(r.Verdict.Findings) != 3 {
		t.Fatalf("want held with data loss, open port and low budget, got %s %+v", r.Status, r.Verdict.Findings)
	}
	if b.Roll(r.ID) == nil {
		t.Fatal("a held release must not roll out")
	}
	if err := b.Check(r.ID, r.Corrected); err != nil {
		t.Fatal(err)
	}
	if err := b.Roll(r.ID); err != nil || r.Status != "released" || len(r.Steps) != 4 {
		t.Fatalf("want a four step release, got %v %s %d", err, r.Status, len(r.Steps))
	}
}

func TestBurnRateRollsBackAndOpensAnIncident(t *testing.T) {
	b := board()
	r, _ := b.release("REL-203")
	if err := b.Check(r.ID, r.Plan); err != nil {
		t.Fatal(err)
	}
	if err := b.Roll(r.ID); err != nil {
		t.Fatal(err)
	}
	if r.Status != "rolled back" || len(r.Steps) != 2 || len(b.Incidents) != 1 || r.Cost.Gated >= r.Cost.Ungated {
		t.Fatalf("got %s %d steps %d incidents %+v", r.Status, len(r.Steps), len(b.Incidents), r.Cost)
	}
	if b.CloseIncident("INC-31", "tile cache", "", "Mei") == nil {
		t.Fatal("a review without an action must stay open")
	}
	if err := b.CloseIncident("INC-31", "tile cache", "load test large sheets", "Mei"); err != nil {
		t.Fatal(err)
	}
}

func TestCleanChangeShipsInOneStep(t *testing.T) {
	b := board()
	r, _ := b.release("REL-201")
	if err := b.Check(r.ID, r.Plan); err != nil || r.Verdict.Decision != "ship" {
		t.Fatal(err, r.Verdict)
	}
	before := b.Delivery().Releases
	if err := b.Roll(r.ID); err != nil || len(r.Steps) != 1 || b.Delivery().Releases != before+1 {
		t.Fatal(err, r.Steps)
	}
}

func TestWildcardAccessSecretsAndGPUCost(t *testing.T) {
	p, err := ParsePlan([]byte(plan(
		res("a.b", "aws_iam_role_policy", `"create"`, "null", `{"policy": "{\"Statement\":[{\"Effect\":\"Allow\",\"Action\":[\"*\"]}]}"}`),
		res("c.d", "aws_lambda_function", `"create"`, "null", `{"environment": {"API_TOKEN": "abc"}}`),
		res("e.f", "aws_eks_node_group", `"update"`, `{"scaling_config": [{"desired_size": 2}]}`,
			`{"instance_types": ["g5.2xlarge"], "scaling_config": [{"desired_size": 6}]}`),
	)))
	if err != nil {
		t.Fatal(err)
	}
	f := PlanFindings(p)
	if len(f) != 3 || !strings.Contains(f[2].Why, "$3,539") {
		t.Fatalf("%+v", f)
	}
}

func TestHTTP(t *testing.T) {
	s := httptest.NewServer(Handler())
	defer s.Close()
	for _, c := range []struct {
		method, path, body string
		want               int
	}{
		{"GET", "/health", "", 200},
		{"GET", "/", "", 200},
		{"GET", "/api/state", "", 200},
		{"POST", "/api/releases/REL-201/roll", "", 409},
		{"POST", "/api/releases/REL-201/check", `{"plan":"{}"}`, 409},
		{"POST", "/api/releases/REL-201/check", `nope`, 400},
		{"POST", "/api/reset", "", 200},
	} {
		req, _ := http.NewRequest(c.method, s.URL+c.path, strings.NewReader(c.body))
		res, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		res.Body.Close()
		if res.StatusCode != c.want {
			t.Fatalf("%s %s: got %d want %d", c.method, c.path, res.StatusCode, c.want)
		}
	}
}
