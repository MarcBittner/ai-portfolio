package fleet

import (
	"math"
	"testing"
)

func TestBudgetMinutes(t *testing.T) {
	if got := BudgetMinutes(99.9); math.Abs(got-43.2) > 1e-6 {
		t.Fatalf("got %v", got)
	}
}

func TestPageNeedsBothWindows(t *testing.T) {
	i := Instance{SLA: 99.9, Err1h: 0.02, Err5m: 0.0001, Err6h: 0.0005}
	if Verdict(i) == "page" {
		t.Fatal("a recovered spike must not page")
	}
}

func TestDrift(t *testing.T) {
	for _, r := range Board() {
		switch r.Name {
		case "juniper":
			if len(r.Drift) != 0 {
				t.Fatalf("juniper should be clean: %v", r.Drift)
			}
		case "cobalt":
			if len(r.Drift) != 1 {
				t.Fatalf("cobalt should drift on app version only: %v", r.Drift)
			}
		}
	}
	if Board()[0].Verdict != "page" {
		t.Fatal("paging instances sort first")
	}
}

func TestFirstLooks(t *testing.T) {
	want := map[string]struct {
		verdict string
		command bool
		cites   int
	}{"A-101": {"page", true, 2}, "A-102": {"page", true, 2}, "A-103": {"ok", false, 0}}
	for id, w := range want {
		a, i, ok := Find(id)
		if !ok {
			t.Fatal(id)
		}
		f := Investigate(a, i)
		if f.Verdict != w.verdict || (f.Command != "") != w.command || len(f.Cites) != w.cites {
			t.Errorf("%s: %s %q %v", id, f.Verdict, f.Command, f.Cites)
		}
	}
}

func TestTwoCausesMeansNoGuess(t *testing.T) {
	a := Alert{Evidence: []Evidence{{"E1", "log", "certificate has expired"}, {"E2", "log", "OOMKilled"}, {"E3", "helm", "memory limit"}}}
	f := Investigate(a, Instance{SLA: 99.9, Err1h: 0.05, Err5m: 0.05})
	if f.Command != "" {
		t.Fatal("must not propose a command when two causes fit")
	}
}
