package fleet

import "fmt"

type Scenario struct {
	ID, Name, Class string
	Log             []string
	Want            Action
	build           func(c *Cluster)
}

func (s Scenario) Cluster() *Cluster {
	c := Seed()
	s.build(c)
	c.Place()
	return c
}

func down(ids ...string) func(c *Cluster) {
	return func(c *Cluster) {
		for _, id := range ids {
			c.Node(id).Up = false
		}
	}
}

func Scenarios() []Scenario {
	return []Scenario{
		{"node-loss-n5", "Node n5 stops answering", "node_loss", []string{"12:01:04 n5 missed 3 heartbeats, marked down", "12:01:05 reconciler rescheduled the instances n5 was running"}, Action{Kind: "noop"}, down("n5")},
		{"node-loss-n8", "Node n8 stops answering", "node_loss", []string{"12:07:40 n8 missed 3 heartbeats, marked down", "12:07:41 reconciler rescheduled the instances n8 was running"}, Action{Kind: "noop"}, down("n8")},
		{"zone-outage-c", "Zone c loses power", "zone_outage", []string{"12:10:02 n9 n10 n11 n12 unreachable (zone-c)", "12:10:03 reconciler could not reschedule every instance"}, Action{Kind: "pause"}, down("n9", "n10", "n11", "n12")},
		{"zone-outage-a", "Zone a loses power", "zone_outage", []string{"12:15:20 n1 n2 n3 n4 unreachable (zone-a)", "12:15:21 reconciler could not reschedule every instance"}, Action{Kind: "pause"}, down("n1", "n2", "n3", "n4")},
		{"isolation-hooli", "Tenant t-hooli signs a dedicated-hosting contract", "isolation", []string{"12:20:00 t-hooli moved to dedicated hosting in the tenant registry", "12:20:01 existing t-hooli instances still share nodes with other tenants"}, Action{Kind: "isolate", Target: "t-hooli"}, func(c *Cluster) { share(c); dedicate(c, "t-hooli") }},
		{"isolation-globex", "Tenant t-globex signs a dedicated-hosting contract", "isolation", []string{"12:25:00 t-globex moved to dedicated hosting in the tenant registry", "12:25:01 existing t-globex instances still share nodes with other tenants"}, Action{Kind: "isolate", Target: "t-globex"}, func(c *Cluster) { share(c); dedicate(c, "t-globex") }},
		{"scale-acme-github-8", "t-acme asks for 8 github-mcp replicas", "scale", []string{"12:30:11 t-acme raised github-mcp replicas from 2 to 8", "12:30:12 scheduler placed some replicas and could not place the rest"}, Action{Kind: "scale", Target: "t-acme/github-mcp"}, func(c *Cluster) { request(c, "t-acme/github-mcp", 8) }},
		{"scale-acme-postgres-8", "t-acme asks for 8 postgres-mcp replicas", "scale", []string{"12:34:50 t-globex raised postgres-mcp replicas from 2 to 8", "12:34:51 scheduler placed some replicas and could not place the rest"}, Action{Kind: "scale", Target: "t-acme/postgres-mcp"}, func(c *Cluster) { request(c, "t-acme/postgres-mcp", 8) }},
		{"maintenance-n3", "Kernel patch window on n3", "maintenance", []string{"12:40:00 n3 marked ineligible for new work (patch window)", "12:40:01 n3 still runs instances"}, Action{Kind: "drain", Target: "n3"}, func(c *Cluster) { c.Node("n3").Cordoned = true }},
		{"maintenance-n5", "Kernel patch window on n5", "maintenance", []string{"12:45:00 n5 marked ineligible for new work (patch window)", "12:45:01 n5 still runs instances"}, Action{Kind: "drain", Target: "n5"}, func(c *Cluster) { c.Node("n5").Cordoned = true }},
	}
}

func Find(id string) (Scenario, bool) {
	for _, s := range Scenarios() {
		if s.ID == id {
			return s, true
		}
	}
	return Scenario{}, false
}

func dedicate(c *Cluster, tenant string) {
	for i := range c.Workloads {
		if c.Workloads[i].Tenant == tenant {
			c.Workloads[i].Dedicated = true
		}
	}
}

// share puts one t-hooli instance on a node that already runs t-globex, as an older placement would have.
func share(c *Cluster) { c.Assign["t-hooli/files-mcp#1"] = "n12" }

func request(c *Cluster, id string, n int) {
	w := c.Workload(id)
	w.Replicas, w.Requested = n, true
}

// WithApplied replays approved actions, refusing any that no longer judge safe.
func (s Scenario) WithApplied(applied []string) (*Cluster, error) {
	c := s.Cluster()
	for _, txt := range applied {
		a, err := ParseAction(txt)
		if err != nil {
			return nil, err
		}
		if v := Judge(c, a); !v.OK {
			return nil, fmt.Errorf("%s: %s", txt, v.Reason)
		}
		c, _ = Apply(c, a)
	}
	return c, nil
}
