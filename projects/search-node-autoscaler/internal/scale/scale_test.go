package scale

import "testing"

func TestEvalCases(t *testing.T) {
	for _, c := range Eval() {
		if !c.Pass {
			t.Errorf("%s: want %s, got %s", c.Name, c.Want, c.Got)
		}
	}
}

func TestNeverBreaksFloorOrCap(t *testing.T) {
	for _, s := range Scenarios() {
		r := Simulate(s)
		floor, _ := Floor(s.Index, s.Node, s.Policy)
		for _, d := range r.Decisions {
			if d.Serving < floor || d.Serving+d.Warming+max(d.Delta, 0) > s.Policy.MaxNodes {
				t.Fatalf("%s minute %d: %d serving, %d warming, delta %d", s.ID, d.Minute, d.Serving, d.Warming, d.Delta)
			}
		}
	}
}

func TestScaleDownOneNodeAtATimeAfterCooldown(t *testing.T) {
	s, _ := Find("night-lull")
	last := -100
	for _, d := range Simulate(s).Decisions {
		if d.Action == "scale-down" {
			if d.Delta != -1 || d.Minute-last < s.Policy.DownCooldownMin {
				t.Fatalf("minute %d: delta %d, %d min after the last", d.Minute, d.Delta, d.Minute-last)
			}
			last = d.Minute
		}
	}
	if last < 0 {
		t.Fatal("never scaled down")
	}
}

func TestCheck(t *testing.T) {
	p := DefaultPolicy()
	if err := Check(p); err != nil {
		t.Fatal(err)
	}
	p.MinNodes = 20
	if Check(p) == nil {
		t.Error("accepted min > max")
	}
}

func TestSavesAgainstStaticPeak(t *testing.T) {
	s, _ := Find("flash-spike")
	if r := Simulate(s).Summary; r.SavedVsStatic <= 0 {
		t.Errorf("autoscaled cost %.2f not below static %.2f", r.CostUSD, r.StaticCostUSD)
	}
}
