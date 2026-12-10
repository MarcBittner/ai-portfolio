package forge

import (
	"context"
	"testing"
)

func run(t *testing.T, id, target string, b Brain) Run {
	t.Helper()
	s, ok := SampleByID(id)
	if !ok {
		t.Fatalf("no sample %s", id)
	}
	return Execute(context.Background(), Run{Sample: id, Target: target}, s, b, func(Run) {})
}

func TestEvalGate(t *testing.T) {
	for _, r := range RunEval().Rows {
		if !r.OK {
			t.Errorf("%s %q: want %s got %s", r.Class, r.Case, r.Want, r.Got)
		}
	}
}

func TestRepairAfterFailedBuild(t *testing.T) {
	r := run(t, "status-board", AirGapped, Scripted{})
	if len(r.Attempts) != 2 || r.Attempts[0].Report.Passed() || r.Bundle == nil {
		t.Fatalf("want fail then pass with a bundle, got %d attempts, %s", len(r.Attempts), r.Status)
	}
	if again := run(t, "status-board", AirGapped, Scripted{}); again.Bundle.Digest != r.Bundle.Digest {
		t.Fatal("bundle digest is not reproducible")
	}
}

func TestNoBundleWhenBlocked(t *testing.T) {
	for _, id := range []string{"telemetry-relay", "host-collector"} {
		if r := run(t, id, AirGapped, Scripted{}); r.Status != "failed" || r.Bundle != nil {
			t.Errorf("%s: %s", id, r.Status)
		}
	}
}

func TestApproval(t *testing.T) {
	s, _ := SampleByID("telemetry-relay")
	r := run(t, "telemetry-relay", Connected, Scripted{})
	if r.Bundle != nil {
		t.Fatal("bundle built before approval")
	}
	if _, err := Decide(r, s, " ", true); err == nil {
		t.Fatal("approval without a name")
	}
	ok, err := Decide(r, s, "Sam", true)
	if err != nil || ok.Bundle == nil {
		t.Fatal("approved run has no bundle", err)
	}
	if _, err := Decide(ok, s, "Sam", true); err == nil {
		t.Fatal("decided twice")
	}
	no, _ := Decide(r, s, "Sam", false)
	if no.Status != "failed" || no.Bundle != nil {
		t.Fatal("refused run built")
	}
}

func TestSandboxRefusesPolicyWrite(t *testing.T) {
	r := run(t, "map-tiles", AirGapped, Scripted{})
	first := r.Attempts[0]
	if len(first.Refused) != 1 || first.Refused[0] != "policy.yaml" || r.Status != "passed" {
		t.Fatalf("refused=%v status=%s", first.Refused, r.Status)
	}
}

func TestParsePlan(t *testing.T) {
	p, err := ParsePlan("Sure:\n```json\n{\"images\":[\"a:1\"],\"expose\":[{\"service\":\"s\",\"port\":80}],\"egress\":[]}\n```")
	if err != nil || len(p.Images) != 1 || p.Expose[0].Port != 80 {
		t.Fatal(p, err)
	}
	if _, err := ParsePlan("no"); err == nil {
		t.Fatal("accepted prose")
	}
}
