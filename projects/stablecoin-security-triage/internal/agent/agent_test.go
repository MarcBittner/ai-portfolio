package agent

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"triage/internal/dataset"
	"triage/internal/guard"
)

func run(t *testing.T, o Options) *Run {
	r := NewRun("t", o, 400)
	r.Execute(0)
	return r
}

func ids(r *Run) map[string]Finding {
	m := map[string]Finding{}
	for _, f := range r.Findings() {
		m[f.ID] = f
	}
	return m
}

func TestVerifierReportsTwelveAndDismissesDecoys(t *testing.T) {
	r := run(t, Options{})
	got := ids(r)
	if len(got) != 12 {
		t.Fatalf("want 12 findings, got %d", len(got))
	}
	for _, d := range []string{"A10", "A11", "A12"} {
		if _, ok := got[d]; ok {
			t.Fatalf("decoy %s reported as a finding", d)
		}
	}
	if n := len(r.Dismissed()); n != 3 {
		t.Fatalf("want 3 dismissed alerts, got %d", n)
	}
	for _, g := range []string{"G04", "G05", "G06", "G07", "G08"} {
		if _, ok := got[g]; ok {
			t.Fatalf("clean grant %s reported", g)
		}
	}
	if r.State() != "done" {
		t.Fatal(r.State())
	}
}

func TestSkippingVerifierReportsDecoys(t *testing.T) {
	got := ids(run(t, Options{SkipVerifier: true}))
	for _, d := range []string{"A10", "A11", "A12"} {
		if _, ok := got[d]; !ok {
			t.Fatalf("without the verifier %s should be reported", d)
		}
	}
}

func TestEveryFindingHasReproducibleEvidence(t *testing.T) {
	r := run(t, Options{})
	for _, f := range r.Findings() {
		if len(f.Evidence) < 2 {
			t.Fatalf("%s has %d evidence items", f.ID, len(f.Evidence))
		}
		for _, e := range f.Evidence {
			out, err := Exec(NewGuard(1), r.D, e.Call)
			if err != nil || Hash(out) != e.Hash {
				t.Fatalf("%s: replay of %s differs (%v)", f.ID, e.Call, err)
			}
		}
	}
}

func TestEveryDetectionPassesItsOwnTest(t *testing.T) {
	n := 0
	for _, f := range run(t, Options{}).Findings() {
		if f.Rule == nil {
			if f.Class != "access-review" {
				t.Fatalf("%s has no rule", f.ID)
			}
			continue
		}
		n++
		if !f.RuleTest.Pass || len(f.RuleTest.FalseHits) != 0 {
			t.Fatalf("%s rule %s: %+v", f.ID, f.Rule.ID, f.RuleTest)
		}
	}
	if n != 9 {
		t.Fatalf("want 9 rules, got %d", n)
	}
}

func TestSeverityHasReasons(t *testing.T) {
	for _, f := range run(t, Options{}).Findings() {
		if len(f.Reasons) == 0 || f.Severity == "" || f.Fix.Text == "" || f.Fix.Step == "" {
			t.Fatalf("%s missing reasoning or fix", f.ID)
		}
	}
}

func TestScopeWriteAndKill(t *testing.T) {
	d := dataset.Load()
	g := NewGuard(10)
	if _, err := Exec(g, d, Call{"search_events", map[string]string{"account": "treasury-airgap"}}); err == nil {
		t.Fatal("out-of-scope account must be refused")
	}
	if _, err := Exec(g, d, Call{"revoke_access", map[string]string{}}); err == nil {
		t.Fatal("write tool must be refused")
	}
	r := run(t, Options{KillAfter: 6})
	if r.State() != "stopped" || r.G.Used() != 6 {
		t.Fatalf("kill: state %s used %d", r.State(), r.G.Used())
	}
	if _, err := Exec(r.G, r.D, Call{"get_alert", map[string]string{"alert": "A01"}}); err != guard.ErrKilled {
		t.Fatalf("after kill every call is refused, got %v", err)
	}
}

func TestBudgetStopsRun(t *testing.T) {
	r := NewRun("b", Options{}, 7)
	r.Execute(0)
	if r.State() != "stopped" || !strings.Contains(r.View(0).StopMsg, "budget") {
		t.Fatalf("%s %q", r.State(), r.View(0).StopMsg)
	}
}

func TestAgentDoesNotImportGroundTruth(t *testing.T) {
	files, _ := filepath.Glob("*.go")
	for _, f := range files {
		if strings.HasSuffix(f, "_test.go") {
			continue
		}
		b, _ := os.ReadFile(f)
		if strings.Contains(string(b), "triage/internal/eval") || strings.Contains(string(b), "Decoys") {
			t.Fatalf("%s reaches the ground truth", f)
		}
	}
}
