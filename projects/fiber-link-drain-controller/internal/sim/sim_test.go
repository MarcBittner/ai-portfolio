package sim

import "testing"

func TestEveryScenarioBehaves(t *testing.T) {
	for _, c := range Eval() {
		if !c.OK {
			t.Errorf("%s: %s", c.Name, c.Detail)
		}
	}
}

func TestControllerNeverMakesThingsWorse(t *testing.T) {
	for _, s := range Scenarios() {
		if r := Simulate(s); r.BadWithController > r.BadWithout {
			t.Errorf("%s: %d > %d", s.ID, r.BadWithController, r.BadWithout)
		}
	}
}
