package eval

import "testing"

func TestCorpusPasses(t *testing.T) {
	r := Run()
	for _, c := range r.Cases {
		if !c.OK {
			t.Errorf("%+v", c)
		}
	}
	if !r.Pass || r.Total < 18 {
		t.Fatalf("pass=%v total=%d", r.Pass, r.Total)
	}
}
