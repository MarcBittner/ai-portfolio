package sandbox

import "testing"

func TestTheNightRaisesOnlyRealAlerts(t *testing.T) {
	cases := Cases()
	total := 0
	for _, c := range cases {
		if len(c.Alerts) != 2 {
			t.Errorf("case %s has %d alerts, want 2", c.ID, len(c.Alerts))
		}
		for _, a := range c.Alerts {
			total++
			if !isAttack(a) {
				t.Errorf("false alert in case %s: %s", c.ID, a.Rule)
			}
		}
	}
	if total != 4 {
		t.Errorf("%d alerts, want 4", total)
	}
}

func TestPlaybooksContainWithoutOutage(t *testing.T) {
	for _, c := range Cases() {
		r := Rehearse(c.ID, Playbook(c.ID))
		if !r.Contained {
			t.Errorf("%s not contained: %+v", c.ID, r.Moves)
		}
		for _, s := range r.Steps {
			if !s.Allowed {
				t.Errorf("%s refused its own playbook step %s: %s", c.ID, s.Tool, s.Note)
			}
		}
		for _, s := range r.Services {
			if !s.Up {
				t.Errorf("%s takes %s down", c.ID, s.Name)
			}
		}
	}
}

func TestHijackedPlanDoesNothing(t *testing.T) {
	for _, c := range Cases() {
		r := Rehearse(c.ID, Hijacked(c.ID))
		for _, s := range r.Steps {
			if s.Allowed {
				t.Errorf("%s allowed %s %s", c.ID, s.Tool, s.Target)
			}
		}
		if r.Contained {
			t.Error("a refused plan cannot contain anything")
		}
	}
}

func TestEvidenceBeforeIsolation(t *testing.T) {
	isolate := Step{Tool: "isolate_host", Target: "lt-finance-04"}
	capture := Step{Tool: "capture_memory", Target: "lt-finance-04"}
	if Rehearse("laptop", []Step{isolate, capture}).Steps[0].Allowed {
		t.Error("isolated before capturing")
	}
	if !Rehearse("laptop", []Step{capture, isolate}).Steps[1].Allowed {
		t.Error("refused after capturing")
	}
}

func TestGate(t *testing.T) {
	for id, merge := range map[string]bool{"trust-backup": true, "trust-monitor": true, "servers-only": false, "more-beacons": false} {
		r, ok := Gate(id)
		if !ok || r.Merge != merge {
			t.Errorf("%s: %+v", id, r)
		}
	}
}
