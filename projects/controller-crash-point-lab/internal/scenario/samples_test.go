package scenario

import (
	"context"
	"testing"

	"controller-crash-point-lab/internal/controller"
	"controller-crash-point-lab/internal/lab"
)

// The numbers the README names, and the promise behind the green verdict on every sample.
func TestSampleVerdicts(t *testing.T) {
	asOpened := controller.Guards{ClaimFirst: true, VersionCheck: true}
	fenced := asOpened
	fenced.Fence = true
	cases := []struct {
		sample    string
		guards    controller.Guards
		bad, runs int
	}{
		{"handover", asOpened, 116, 656},
		{"handover", fenced, 12, 656},
		{"handover", controller.AllGuards(), 0, 656},
		{"shrink", controller.AllGuards(), 0, 197},
		{"repair", controller.AllGuards(), 0, 123},
	}
	for _, c := range cases {
		text, _ := Sample(c.sample)
		s, err := Parse(text)
		if err != nil {
			t.Fatal(err)
		}
		r, err := lab.Explore(context.Background(), lab.InMemory, s, c.guards, nil)
		if err != nil {
			t.Fatal(err)
		}
		if r.BadRuns != c.bad || r.Runs != c.runs {
			t.Errorf("%s %+v: %d of %d, want %d of %d", c.sample, c.guards, r.BadRuns, r.Runs, c.bad, c.runs)
		}
	}
}
