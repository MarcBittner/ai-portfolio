// Package lab runs the real controller through one change, breaks it at every write in turn, lets a
// controller recover, and checks what each customer is left with.
package lab

import (
	"fmt"

	"controller-crash-point-lab/api/v1alpha1"
)

const (
	MaxMachines = 12
	MaxClusters = 4
	MaxServers  = 8 // one cluster's order
)

type Machine struct {
	Name string
	Rack string
	// Faulty machines are reported for repair when the change begins.
	Faulty bool
}

// Cluster is one order. An empty Then means the order arrives with the change. Any other value means
// the cluster is built beforehand and then is deleted, kept, or given another number of workers.
type Cluster struct {
	Name    string
	Spec    v1alpha1.TenantClusterSpec
	Then    string // "", "delete", "keep" or "workers"
	Workers int    // the new number when Then is "workers"
}

type Scenario struct {
	Machines []Machine
	Clusters []Cluster
}

func (s Scenario) machineNames() []string {
	var out []string
	for _, m := range s.Machines {
		out = append(out, m.Name)
	}
	return out
}

// Check refuses a scenario whose starting point cannot be built or that is too big to explore.
func (s Scenario) Check() error {
	if len(s.Machines) == 0 || len(s.Clusters) == 0 {
		return fmt.Errorf("at least one Machine and one TenantCluster are needed")
	}
	if len(s.Machines) > MaxMachines || len(s.Clusters) > MaxClusters {
		return fmt.Errorf("at most %d Machines and %d TenantClusters", MaxMachines, MaxClusters)
	}
	built, change := 0, false
	for _, m := range s.Machines {
		change = change || m.Faulty
	}
	for _, c := range s.Clusters {
		n := c.Spec.ControlPlanes + c.Spec.Workers
		if n > MaxServers || c.Spec.ControlPlanes+c.Workers > MaxServers {
			return fmt.Errorf("%s: at most %d servers in one cluster", c.Name, MaxServers)
		}
		if c.Then != "" {
			built += n
		}
		change = change || c.Then != "keep"
	}
	if built > len(s.Machines) {
		return fmt.Errorf("the clusters that exist at the start need %d servers, but there are %d Machines", built, len(s.Machines))
	}
	if !change {
		return fmt.Errorf("nothing changes: add an order, or mark a cluster or Machine with the %q annotation", "lab.example.com/then")
	}
	return nil
}
