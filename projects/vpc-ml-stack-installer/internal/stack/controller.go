package stack

import (
	"errors"
	"fmt"
	"slices"
	"strings"
)

type Status struct {
	Resource
	Phase string `json:"phase"` // Pending, Ready, Drifted, Degraded
	Note  string `json:"note,omitempty"`
}

type Event struct {
	ID   string `json:"id"`
	Text string `json:"text"`
}

// Cluster is a simulated MLStack custom resource: the approved spec plus observed state.
type Cluster struct {
	Account   Account  `json:"account"`
	Approver  string   `json:"approver"`
	Resources []Status `json:"resources"`
	Events    []Event  `json:"events"`
	lostGPUs  int
}

var Faults = []string{"mesh-drift", "public-drift", "gpu-node-lost"}

func (c *Cluster) log(format string, args ...any) {
	c.Events = append(c.Events, Event{ID: fmt.Sprintf("E%d", len(c.Events)+1), Text: fmt.Sprintf(format, args...)})
}

// Install refuses a failing account, a missing approver or a plan that changed after review.
func Install(a Account, approver, hash string) (*Cluster, error) {
	if n := len(Failed(Policy(a))); n > 0 {
		return nil, fmt.Errorf("%d policy checks fail; nothing is installed", n)
	}
	approver = strings.TrimSpace(approver)
	if approver == "" || len(approver) > 60 {
		return nil, errors.New("a named approver is required")
	}
	if hash != Hash(a) {
		return nil, errors.New("the plan changed since it was reviewed; check it again")
	}
	c := &Cluster{Account: a, Approver: approver, Events: []Event{}}
	for _, r := range Plan(a) {
		c.Resources = append(c.Resources, Status{Resource: r, Phase: "Pending"})
	}
	c.log("%s approved plan %s", approver, hash)
	c.Reconcile()
	return c, nil
}

func (c *Cluster) find(id string) *Status {
	for i := range c.Resources {
		if c.Resources[i].ID == id {
			return &c.Resources[i]
		}
	}
	return nil
}

func (c *Cluster) ready(ids []string) bool {
	for _, id := range ids {
		if r := c.find(id); r == nil || r.Phase != "Ready" {
			return false
		}
	}
	return true
}

func (c *Cluster) freeGPUs() int { return c.Account.GPUQuota - c.lostGPUs }

// Reconcile moves observed state toward the approved spec until a pass changes nothing.
func (c *Cluster) Reconcile() int {
	actions := 0
	for changed := true; changed; {
		changed = false
		for i := range c.Resources {
			r := &c.Resources[i]
			switch {
			case r.Phase == "Drifted":
				c.log("%s: reverted to the approved spec (%s)", r.ID, r.Spec)
				r.Phase, r.Note = "Ready", ""
			case r.Phase == "Degraded" && r.ID == "gpu-pool":
				c.log("gpu-pool: replaced the lost node, %d GPUs back", c.lostGPUs)
				c.lostGPUs = 0
				r.Phase, r.Note = "Ready", ""
			case r.Phase == "Degraded" && c.lostGPUs == 0:
				c.log("%s: all replicas scheduled again", r.ID)
				r.Phase, r.Note = "Ready", ""
			case r.Phase == "Pending" && c.ready(r.Needs):
				c.log("%s: created with %s and ready", r.ID, r.Tool)
				r.Phase = "Ready"
			default:
				continue
			}
			changed = true
			actions++
		}
	}
	return actions
}

// Inject changes observed state behind the controller's back.
func (c *Cluster) Inject(fault string) error {
	if !slices.Contains(Faults, fault) {
		return errors.New("unknown fault")
	}
	if c.Health().Ready != len(c.Resources) {
		return errors.New("reconcile first; one fault at a time")
	}
	drift := func(id, note string) {
		r := c.find(id)
		r.Phase, r.Note = "Drifted", note
		c.log("%s: drift found, %s", id, note)
	}
	switch fault {
	case "mesh-drift":
		drift("mesh", "someone set mTLS to PERMISSIVE by hand")
	case "public-drift":
		drift("sso", "someone added a public load balancer that skips sign-in")
	case "gpu-node-lost":
		c.lostGPUs = min(4, c.Account.GPUQuota)
		p := c.find("gpu-pool")
		p.Phase, p.Note = "Degraded", fmt.Sprintf("a node with %d GPUs stopped answering", c.lostGPUs)
		c.log("gpu-pool: %s", p.Note)
		free := c.freeGPUs()
		for _, m := range c.Account.Models {
			fit := min(m.Replicas, free/m.GPUs)
			free -= fit * m.GPUs
			if fit < m.Replicas {
				r := c.find("model-" + m.Name)
				r.Phase, r.Note = "Degraded", fmt.Sprintf("%d of %d replicas running", fit, m.Replicas)
				c.log("model-%s: %s", m.Name, r.Note)
			}
		}
	}
	return nil
}

type Health struct {
	Verdict  string   `json:"verdict"`
	Ready    int      `json:"ready"`
	Total    int      `json:"total"`
	GPUsUsed int      `json:"gpus_used"`
	GPUs     int      `json:"gpus_available"`
	Problems []string `json:"problems"`
}

func (c *Cluster) Health() Health {
	h := Health{Verdict: "healthy", Total: len(c.Resources), GPUsUsed: min(c.Account.GPUsNeeded(), c.freeGPUs()), GPUs: c.freeGPUs(), Problems: []string{}}
	for _, r := range c.Resources {
		if r.Phase == "Ready" {
			h.Ready++
			continue
		}
		h.Verdict = "degraded"
		h.Problems = append(h.Problems, r.ID+": "+r.Note)
	}
	return h
}

// Facts is what the model may word, plus the text shown when it cannot or invents something.
func (c *Cluster) Facts() (facts, fallback string) {
	h := c.Health()
	last := c.Events[max(0, len(c.Events)-6):]
	var ev []string
	for _, e := range last {
		ev = append(ev, "["+e.ID+"] "+e.Text)
	}
	problems := "none"
	if len(h.Problems) > 0 {
		problems = strings.Join(h.Problems, "; ")
	}
	facts = fmt.Sprintf("Customer: %s. Stack health: %s. %d of %d resources ready. %d of %d GPUs in use. Open problems: %s.\nRecent events:\n%s",
		c.Account.Customer, h.Verdict, h.Ready, h.Total, h.GPUsUsed, h.GPUs, problems, strings.Join(ev, "\n"))
	fallback = fmt.Sprintf("The ML serving stack is %s: %d of %d resources are ready and %d of %d GPUs are in use. Open problems: %s. Latest event [%s]: %s.",
		h.Verdict, h.Ready, h.Total, h.GPUsUsed, h.GPUs, problems, last[len(last)-1].ID, last[len(last)-1].Text)
	return facts, fallback
}
