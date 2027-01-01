package lab

import (
	"fmt"
	"math/rand"
	"testing"

	"controller-crash-point-lab/internal/controller"
)

// The samples are few, so 40 random changes (repairs, growth, shrinking, deletion, new orders) have
// to come out without harm too. The seed is fixed: a failure can be repeated.
func TestRandomChangesEndWithoutHarm(t *testing.T) {
	r := rand.New(rand.NewSource(10))
	for done := 0; done < 40; {
		var s Scenario
		for i := range 2 + r.Intn(5) {
			s.Machines = append(s.Machines, Machine{Name: fmt.Sprintf("m%02d", i+1), Rack: fmt.Sprintf("r%d", 1+r.Intn(3)), Faulty: r.Intn(4) == 0})
		}
		for i := range 1 + r.Intn(MaxClusters) {
			c := Cluster{Name: fmt.Sprintf("c%d", i), Spec: spec(fmt.Sprintf("customer%d", i), 1+2*r.Intn(2), r.Intn(3)), Then: []string{"", "delete", "keep", "workers"}[r.Intn(4)]}
			if c.Then == "workers" {
				c.Workers = (c.Spec.Workers + 1 + r.Intn(2)) % 3
			}
			s.Clusters = append(s.Clusters, c)
		}
		if s.Check() != nil {
			continue
		}
		done++
		if report := explore(t, s, controller.AllGuards()); report.BadRuns != 0 {
			t.Errorf("%d of %d runs end in harm: %+v", report.BadRuns, report.Runs, s)
		}
	}
}
