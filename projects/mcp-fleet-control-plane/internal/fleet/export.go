package fleet

import (
	"fmt"
	"sort"
	"strings"
)

func zonesOf(c *Cluster, w Workload) []string {
	seen := map[string]bool{}
	for r := 0; r < w.Replicas; r++ {
		if nid, ok := c.Assign[ikey(w.ID(), r)]; ok {
			seen[c.Node(nid).Zone] = true
		}
	}
	var out []string
	for z := range seen {
		out = append(out, fmt.Sprintf("%q", z))
	}
	sort.Strings(out)
	return out
}

// Nomad renders one job per running workload from the live placement.
func Nomad(c *Cluster) string {
	var b strings.Builder
	for _, w := range c.Workloads {
		if w.Paused {
			continue
		}
		name := strings.ReplaceAll(w.ID(), "/", "-")
		fmt.Fprintf(&b, "job %q {\n  datacenters = [%s]\n  type        = \"service\"\n  meta {\n    tenant   = %q\n    priority = %q\n  }\n", name, strings.Join(zonesOf(c, w), ", "), w.Tenant, fmt.Sprint(w.Priority))
		fmt.Fprintf(&b, "  group \"mcp\" {\n    count = %d\n    constraint {\n      operator = \"distinct_hosts\"\n      value    = \"true\"\n    }\n", w.Replicas)
		if w.Dedicated {
			fmt.Fprintf(&b, "    constraint {\n      attribute = \"${meta.pool}\"\n      value     = %q\n    }\n", w.Tenant)
		} else {
			b.WriteString("    constraint {\n      attribute = \"${meta.pool}\"\n      value     = \"shared\"\n    }\n")
		}
		fmt.Fprintf(&b, "    spread {\n      attribute = \"${node.datacenter}\"\n    }\n    task \"server\" {\n      driver = \"docker\"\n      config {\n        image = \"registry.example/mcp/%s:stable\"\n      }\n      resources {\n        cpu    = %d\n        memory = %d\n      }\n    }\n  }\n}\n\n", strings.TrimSuffix(w.Name, "-mcp"), w.CPU, w.Mem)
	}
	return b.String()
}

// Terraform renders the node map: zone, size and the pool each node must carry for the jobs above.
func Terraform(c *Cluster) string {
	pool := map[string]string{}
	for k, nid := range c.Assign {
		wid, _ := splitKey(k)
		if w := c.Workload(wid); w.Dedicated {
			pool[nid] = w.Tenant
		}
	}
	var b strings.Builder
	b.WriteString("locals {\n  nodes = {\n")
	for _, n := range c.Nodes {
		p := pool[n.ID]
		if p == "" {
			p = "shared"
		}
		state := "active"
		if !n.Up {
			state = "replace"
		} else if n.Cordoned {
			state = "drain"
		}
		fmt.Fprintf(&b, "    %s = { zone = %q, cpu_mhz = %d, memory_mb = %d, pool = %q, state = %q }\n", n.ID, n.Zone, n.CPU, n.Mem, p, state)
	}
	b.WriteString("  }\n}\n\nresource \"aws_instance\" \"node\" {\n  for_each          = { for k, v in local.nodes : k => v if v.state != \"replace\" }\n  availability_zone = \"us-east-1${substr(each.value.zone, -1, 1)}\"\n  instance_type     = each.value.cpu_mhz >= 4000 ? \"m6g.large\" : \"t4g.small\"\n  tags = {\n    nomad_pool = each.value.pool\n    nomad_node = each.key\n  }\n}\n")
	return b.String()
}
