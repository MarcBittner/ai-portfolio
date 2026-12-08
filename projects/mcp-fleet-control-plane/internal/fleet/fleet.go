package fleet

import (
	"fmt"
	"sort"
	"strconv"
	"strings"
)

type Node struct {
	ID       string `json:"id"`
	Zone     string `json:"zone"`
	CPU      int    `json:"cpu"`
	Mem      int    `json:"mem"`
	Up       bool   `json:"up"`
	Cordoned bool   `json:"cordoned"`
}

type Workload struct {
	Tenant    string `json:"tenant"`
	Name      string `json:"name"`
	Replicas  int    `json:"replicas"`
	CPU       int    `json:"cpu"`
	Mem       int    `json:"mem"`
	Priority  int    `json:"priority"`
	Dedicated bool   `json:"dedicated"`
	Paused    bool   `json:"paused"`
	Requested bool   `json:"requested"`
}

func (w Workload) ID() string { return w.Tenant + "/" + w.Name }

type Cluster struct {
	Nodes     []Node
	Workloads []Workload
	Assign    map[string]string
}

func ikey(w string, i int) string { return w + "#" + strconv.Itoa(i) }

func splitKey(k string) (string, int) {
	j := strings.LastIndexByte(k, '#')
	n, _ := strconv.Atoi(k[j+1:])
	return k[:j], n
}

func (c *Cluster) Clone() *Cluster {
	o := &Cluster{Nodes: append([]Node(nil), c.Nodes...), Workloads: append([]Workload(nil), c.Workloads...), Assign: make(map[string]string, len(c.Assign))}
	for k, v := range c.Assign {
		o.Assign[k] = v
	}
	return o
}

func (c *Cluster) Node(id string) *Node {
	for i := range c.Nodes {
		if c.Nodes[i].ID == id {
			return &c.Nodes[i]
		}
	}
	return nil
}

func (c *Cluster) Workload(id string) *Workload {
	for i := range c.Workloads {
		if c.Workloads[i].ID() == id {
			return &c.Workloads[i]
		}
	}
	return nil
}

func (c *Cluster) Tenants() []string {
	seen := map[string]bool{}
	var out []string
	for _, w := range c.Workloads {
		if !seen[w.Tenant] {
			seen[w.Tenant] = true
			out = append(out, w.Tenant)
		}
	}
	sort.Strings(out)
	return out
}

type Inst struct {
	Key string
	W   *Workload
}

// Instances returns every wanted instance, most important first, so scarce capacity goes to critical workloads.
func (c *Cluster) Instances() []Inst {
	var out []Inst
	for i := range c.Workloads {
		w := &c.Workloads[i]
		if w.Paused {
			continue
		}
		for r := 0; r < w.Replicas; r++ {
			out = append(out, Inst{ikey(w.ID(), r), w})
		}
	}
	sort.SliceStable(out, func(a, b int) bool {
		if out[a].W.Priority != out[b].W.Priority {
			return out[a].W.Priority < out[b].W.Priority
		}
		return out[a].Key < out[b].Key
	})
	return out
}

func Seed() *Cluster {
	c := &Cluster{Assign: map[string]string{}}
	for i := 1; i <= 12; i++ {
		c.Nodes = append(c.Nodes, Node{ID: fmt.Sprintf("n%d", i), Zone: "zone-" + string(rune('a'+(i-1)/4)), CPU: 2000, Mem: 4096, Up: true})
	}
	c.Workloads = []Workload{
		{Tenant: "t-acme", Name: "github-mcp", Replicas: 2, CPU: 500, Mem: 512, Priority: 1},
		{Tenant: "t-acme", Name: "postgres-mcp", Replicas: 2, CPU: 600, Mem: 1024, Priority: 1},
		{Tenant: "t-globex", Name: "slack-mcp", Replicas: 3, CPU: 400, Mem: 512, Priority: 2},
		{Tenant: "t-globex", Name: "jira-mcp", Replicas: 2, CPU: 500, Mem: 768, Priority: 2},
		{Tenant: "t-globex", Name: "web-search-mcp", Replicas: 2, CPU: 700, Mem: 1024, Priority: 3},
		{Tenant: "t-initech", Name: "code-exec-mcp", Replicas: 2, CPU: 1500, Mem: 2048, Priority: 1, Dedicated: true},
		{Tenant: "t-umbrella", Name: "browser-mcp", Replicas: 2, CPU: 1500, Mem: 3072, Priority: 2, Dedicated: true},
		{Tenant: "t-hooli", Name: "files-mcp", Replicas: 2, CPU: 400, Mem: 512, Priority: 3},
	}
	c.Place()
	return c
}
