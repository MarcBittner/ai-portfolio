package sim

import "testing"

func TestDeterministicAndBounded(t *testing.T) {
	for _, sc := range Scenarios() {
		a, b := Run(sc, sc.Start), Run(sc, sc.Start)
		if a.PeakLag != b.PeakLag || a.P95 != b.P95 || len(a.Ticks) != sc.Seconds || a.Pass {
			t.Fatalf("%s: %+v", sc.ID, a.Checks)
		}
		for _, k := range a.Ticks {
			if k.Lag < 0 || k.ErrPct < 0 || k.ErrPct > 100 {
				t.Fatalf("%s: %+v", sc.ID, k)
			}
		}
	}
}

func TestMoreConsumersCannotDrainOneHotPartition(t *testing.T) {
	sc, _ := ScenarioByID("hot-partner")
	c := sc.Start
	c.Consumers = 12
	twelve := Run(sc, c)
	c.Consumers = 24
	if more := Run(sc, c); twelve.Pass || more.PeakLag < twelve.PeakLag {
		t.Fatalf("%v %v", twelve.PeakLag, more.PeakLag)
	}
}
