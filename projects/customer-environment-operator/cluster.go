package main

import (
	"errors"
	"fmt"
	"regexp"
	"sort"
)

type Size struct {
	Replicas int `json:"replicas"`
	CPU      int `json:"cpu"`
	DBGB     int `json:"dbGB"`
}

var sizes = map[string]Size{
	"small":  {Replicas: 2, CPU: 1, DBGB: 20},
	"medium": {Replicas: 3, CPU: 2, DBGB: 100},
	"large":  {Replicas: 4, CPU: 3, DBGB: 500},
}

// Creation order. Removal walks it backwards.
var parts = []string{"namespace", "network policy", "access role", "database", "workloads", "ingress and DNS"}

type Pod struct {
	Name   string `json:"name"`
	Node   string `json:"node"`
	CPU    int    `json:"cpu"`
	Reason string `json:"reason,omitempty"`
}

type Environment struct {
	Name     string          `json:"name"`
	Size     string          `json:"size"`
	Deleting bool            `json:"deleting"`
	Have     map[string]bool `json:"have"`
	Snapshot bool            `json:"snapshot"`
	Pods     []Pod           `json:"pods"`
	Status   string          `json:"status"`
	Next     string          `json:"next"`
}

type Node struct {
	Name  string `json:"name"`
	CPU   int    `json:"cpu"`
	Used  int    `json:"used"`
	Ready bool   `json:"ready"`
}

type Cluster struct {
	Nodes  []*Node        `json:"nodes"`
	Envs   []*Environment `json:"environments"`
	Events []string       `json:"events"`
}

func NewCluster() *Cluster {
	c := &Cluster{}
	for _, n := range []string{"node-a", "node-b", "node-c"} {
		c.Nodes = append(c.Nodes, &Node{Name: n, CPU: 12, Ready: true})
	}
	for _, e := range []struct{ name, size string }{{"northwind-robotics", "large"}, {"bluefin-logistics", "medium"}, {"harbor-clinics", "small"}} {
		if err := c.Apply(e.name, e.size); err != nil {
			panic(err)
		}
	}
	c.Settle()
	c.Events = []string{"Three customer environments running."}
	return c
}

var nameRE = regexp.MustCompile(`^[a-z][a-z0-9-]{1,29}$`)

func (c *Cluster) find(name string) *Environment {
	for _, e := range c.Envs {
		if e.Name == name {
			return e
		}
	}
	return nil
}

// Apply records the desired state. Nothing is created until a reconcile pass runs.
func (c *Cluster) Apply(name, size string) error {
	if !nameRE.MatchString(name) {
		return errors.New("name must be 2 to 30 lower-case letters, digits or hyphens, starting with a letter")
	}
	if _, ok := sizes[size]; !ok {
		return errors.New("size must be small, medium or large")
	}
	if e := c.find(name); e != nil {
		if e.Deleting {
			return errors.New(name + " is being removed; wait until it is gone")
		}
		e.Size = size
		c.log("%s: desired size set to %s", name, size)
	} else {
		if len(c.Envs) >= 8 {
			return errors.New("this sample cluster holds at most 8 environments")
		}
		c.Envs = append(c.Envs, &Environment{Name: name, Size: size, Have: map[string]bool{}})
		c.log("%s: requested (%s)", name, size)
	}
	c.refresh()
	return nil
}

func (c *Cluster) Remove(name string) error {
	e := c.find(name)
	if e == nil {
		return errors.New("no environment called " + name)
	}
	e.Deleting = true
	c.log("%s: removal requested", name)
	c.refresh()
	return nil
}

func (c *Cluster) FailNode(name string) error {
	for _, n := range c.Nodes {
		if n.Name == name {
			n.Ready = !n.Ready
			if n.Ready {
				c.log("%s is back", name)
			} else {
				c.log("%s stopped responding", name)
				for _, e := range c.Envs {
					for i := range e.Pods {
						if e.Pods[i].Node == name {
							e.Pods[i].Node = ""
							e.Pods[i].Reason = "node lost"
						}
					}
				}
			}
			c.refresh()
			return nil
		}
	}
	return errors.New("no node called " + name)
}

// Drift deletes a network policy behind the operator's back.
func (c *Cluster) Drift(name string) error {
	e := c.find(name)
	if e == nil || !e.Have["network policy"] {
		return errors.New("that environment has no network policy to delete")
	}
	e.Have["network policy"] = false
	c.log("%s: network policy deleted by hand", name)
	c.refresh()
	return nil
}

func (c *Cluster) log(format string, a ...any) {
	c.Events = append([]string{fmt.Sprintf(format, a...)}, c.Events...)
	if len(c.Events) > 40 {
		c.Events = c.Events[:40]
	}
}

func (c *Cluster) usage() {
	for _, n := range c.Nodes {
		n.Used = 0
		for _, e := range c.Envs {
			for _, p := range e.Pods {
				if p.Node == n.Name {
					n.Used += p.CPU
				}
			}
		}
	}
}

// place picks the ready node with room that holds the fewest pods of this environment, then the most free CPU.
func (c *Cluster) place(e *Environment, cpu int) string {
	c.usage()
	var fit []*Node
	for _, n := range c.Nodes {
		if n.Ready && n.CPU-n.Used >= cpu {
			fit = append(fit, n)
		}
	}
	if len(fit) == 0 {
		return ""
	}
	same := func(n *Node) (k int) {
		for _, p := range e.Pods {
			if p.Node == n.Name {
				k++
			}
		}
		return
	}
	sort.SliceStable(fit, func(i, j int) bool {
		if a, b := same(fit[i]), same(fit[j]); a != b {
			return a < b
		}
		return fit[i].CPU-fit[i].Used > fit[j].CPU-fit[j].Used
	})
	return fit[0].Name
}

func podsMatch(e *Environment) bool {
	s := sizes[e.Size]
	if len(e.Pods) != s.Replicas {
		return false
	}
	for _, p := range e.Pods {
		if p.CPU != s.CPU || p.Node == "" {
			return false
		}
	}
	return true
}

// step does at most one thing for one environment and reports whether it changed anything.
func (c *Cluster) step(e *Environment) bool {
	if e.Deleting {
		for i := len(parts) - 1; i >= 0; i-- {
			part := parts[i]
			if !e.Have[part] {
				continue
			}
			if part == "database" && !e.Snapshot {
				e.Snapshot = true
				c.log("%s: final database snapshot taken", e.Name)
				return true
			}
			if part == "workloads" {
				e.Pods = nil
			}
			e.Have[part] = false
			c.log("%s: removed %s", e.Name, part)
			return true
		}
		return false
	}
	for _, part := range parts {
		if part == "workloads" {
			if c.stepPods(e) {
				return true
			}
			if !podsMatch(e) {
				return false
			}
			continue
		}
		if !e.Have[part] {
			e.Have[part] = true
			c.log("%s: created %s", e.Name, part)
			return true
		}
	}
	return false
}

func (c *Cluster) stepPods(e *Environment) bool {
	s := sizes[e.Size]
	if len(e.Pods) > s.Replicas {
		e.Pods = e.Pods[:s.Replicas]
		c.log("%s: scaled in to %d pods", e.Name, s.Replicas)
		return true
	}
	// One pod at a time, so the others keep serving.
	for i := range e.Pods {
		p := &e.Pods[i]
		if p.CPU == s.CPU && p.Node != "" {
			continue
		}
		old := *p
		p.Node, p.CPU = "", 0
		node := c.place(e, s.CPU)
		if node == "" {
			*p = old
			if p.Node == "" {
				p.CPU, p.Reason = s.CPU, fmt.Sprintf("no ready node has %d free CPU", s.CPU)
			}
			continue
		}
		p.Node, p.CPU, p.Reason = node, s.CPU, ""
		c.log("%s: %s scheduled on %s (%d CPU)", e.Name, p.Name, node, s.CPU)
		return true
	}
	if len(e.Pods) < s.Replicas {
		p := Pod{Name: fmt.Sprintf("api-%d", len(e.Pods)), CPU: s.CPU, Node: c.place(e, s.CPU)}
		if p.Node == "" {
			p.Reason = fmt.Sprintf("no ready node has %d free CPU", s.CPU)
			c.log("%s: %s is pending, %s", e.Name, p.Name, p.Reason)
		} else {
			c.log("%s: %s scheduled on %s (%d CPU)", e.Name, p.Name, p.Node, s.CPU)
		}
		e.Pods = append(e.Pods, p)
		e.Have["workloads"] = true
		return true
	}
	return false
}

// Pass runs one reconcile pass: one step per environment.
func (c *Cluster) Pass() int {
	changed := 0
	for _, e := range c.Envs {
		if c.step(e) {
			changed++
		}
	}
	kept := c.Envs[:0]
	for _, e := range c.Envs {
		gone := e.Deleting
		for _, part := range parts {
			gone = gone && !e.Have[part]
		}
		if gone {
			c.log("%s: gone, snapshot kept", e.Name)
			continue
		}
		kept = append(kept, e)
	}
	c.Envs = kept
	c.refresh()
	return changed
}

func (c *Cluster) Settle() int {
	n := 0
	for n < 200 && c.Pass() > 0 {
		n++
	}
	return n
}

func (c *Cluster) refresh() {
	c.usage()
	for _, e := range c.Envs {
		missing := ""
		for _, part := range parts {
			if !e.Have[part] {
				missing = part
				break
			}
		}
		waiting := 0
		for _, p := range e.Pods {
			if p.Node == "" {
				waiting++
			}
		}
		switch {
		case e.Deleting:
			e.Status, e.Next = "Removing", "remove the last part that still exists"
		case waiting > 0:
			e.Status, e.Next = "Pending pods", fmt.Sprintf("schedule %d pod(s)", waiting)
		case missing != "":
			e.Status, e.Next = "Out of sync", "create "+missing
		case !podsMatch(e):
			e.Status, e.Next = "Updating", "replace pods one at a time"
		default:
			e.Status, e.Next = "Ready", "nothing to do"
		}
	}
}
