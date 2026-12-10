package fleet

import (
	"fmt"
	"math"
	"sort"
	"strings"

	"multi-provider-gpu-fleet-console/internal/authz"
)

// Copy speed between providers, used to price moving a dataset to where the GPUs are.
const copyTBPerHour = 4.0

type Spec struct {
	GPU     string `json:"gpu"`
	Count   int    `json:"count"`
	Hours   int    `json:"hours"`
	Dataset string `json:"dataset"`
}

type Verdict struct {
	Cluster   string   `json:"cluster"`
	Fits      bool     `json:"fits"`
	Reason    string   `json:"reason"`
	Nodes     []string `json:"nodes,omitempty"`
	CopyHours float64  `json:"copyHours"`
	Cost      float64  `json:"cost"`
}

type Plan struct {
	Spec     Spec      `json:"spec"`
	Verdicts []Verdict `json:"verdicts"`
	Pick     string    `json:"pick,omitempty"`
	// Recall lists offers that, taken back, would make the job fit.
	Recall     []string `json:"recall,omitempty"`
	RecallText string   `json:"recallText,omitempty"`
}

type Job struct {
	Name    string `json:"name"`
	org     string
	Cluster string `json:"cluster"`
	GPUs    int    `json:"gpus"`
	Hours   int    `json:"hours"`
}

func (s Spec) validate() error {
	if s.Count < 1 || s.Count > 512 || s.Hours < 1 || s.Hours > 720 {
		return fmt.Errorf("%w: ask for 1 to 512 GPUs for 1 to 720 hours", ErrConflict)
	}
	if s.GPU != "H100" && s.GPU != "A100" {
		return fmt.Errorf("%w: this fleet has H100 and A100 GPUs", ErrConflict)
	}
	return nil
}

func (w *World) plan(p authz.Person, s Spec) (Plan, error) {
	pl := Plan{Spec: s, Verdicts: []Verdict{}}
	if err := s.validate(); err != nil {
		return pl, err
	}
	var data *Dataset
	for i := range w.datasets[p.Org] {
		if w.datasets[p.Org][i].Name == s.Dataset {
			data = &w.datasets[p.Org][i]
		}
	}
	if s.Dataset != "" && data == nil {
		return pl, fmt.Errorf("dataset %q %w", s.Dataset, ErrNotFound)
	}
	need := (s.Count + GPUsPerNode - 1) / GPUsPerNode
	best := math.Inf(1)
	for _, c := range w.mine(p) {
		v := Verdict{Cluster: c.ID}
		nodes, err := w.client(c).Nodes()
		if err != nil {
			return pl, err
		}
		var free []string
		for _, n := range nodes {
			state, _, _ := eligibility(c, n, c.nodes[n.Metadata.Name])
			if state == "free" || state == "idle" || state == "sellable" {
				free = append(free, n.Metadata.Name)
			}
		}
		switch {
		case c.GPU != s.GPU:
			v.Reason = "has " + c.GPU + ", the job needs " + s.GPU
		case data != nil && data.OnlyOn != "" && data.OnlyOn != c.ID:
			v.Reason = data.Name + " is not allowed to leave " + data.OnlyOn
		case len(free) < need:
			v.Reason = fmt.Sprintf("needs %d free nodes, has %d", need, len(free))
		default:
			v.Fits, v.Nodes = true, free[:need]
			v.Reason = "data already here"
			if data != nil && !contains(data.Replicas, c.ID) {
				v.CopyHours = math.Round(data.TB/copyTBPerHour*10) / 10
				v.Reason = fmt.Sprintf("must copy %s first (%.0f TB, about %.1f h)", data.Name, data.TB, v.CopyHours)
			} else if data == nil {
				v.Reason = "free capacity"
			}
			v.Cost = math.Round(float64(need*GPUsPerNode) * c.PaidRate * (float64(s.Hours) + v.CopyHours))
			if v.Cost < best {
				best, pl.Pick = v.Cost, c.ID
			}
		}
		pl.Verdicts = append(pl.Verdicts, v)
	}
	if pl.Pick == "" {
		w.suggestRecall(p, &pl, need, data)
	}
	return pl, nil
}

func (w *World) suggestRecall(p authz.Person, pl *Plan, need int, data *Dataset) {
	var options []*Cluster
	for _, c := range w.mine(p) {
		if c.GPU == pl.Spec.GPU && (data == nil || data.OnlyOn == "" || data.OnlyOn == c.ID) {
			options = append(options, c)
		}
	}
	// Prefer the cluster that already holds the data.
	sort.SliceStable(options, func(i, j int) bool {
		return data != nil && contains(data.Replicas, options[i].ID) && !contains(data.Replicas, options[j].ID)
	})
	for _, c := range options {
		free := 0
		for _, v := range pl.Verdicts {
			if v.Cluster == c.ID {
				nodes, _ := w.client(c).Nodes()
				for _, n := range nodes {
					st, _, _ := eligibility(c, n, c.nodes[n.Metadata.Name])
					if st == "free" || st == "idle" || st == "sellable" {
						free++
					}
				}
			}
		}
		var ids, names []string
		for _, o := range w.offers {
			if o.Cluster == c.ID && o.State == "rented" && free+len(ids) < need {
				ids, names = append(ids, o.ID), append(names, o.Node)
			}
		}
		if free+len(ids) >= need && len(ids) > 0 {
			pl.Recall = ids
			pl.RecallText = fmt.Sprintf("Take back %s from the marketplace and the job fits on %s.", strings.Join(names, " and "), c.ID)
			return
		}
	}
}

func contains(l []string, s string) bool {
	for _, x := range l {
		if x == s {
			return true
		}
	}
	return false
}

// Plan checks every cluster without changing anything.
func (w *World) Plan(p authz.Person, s Spec) (Plan, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if err := w.require(p, authz.RunJobs, "plan"); err != nil {
		return Plan{}, err
	}
	return w.plan(p, s)
}

// Run plans again against live state and creates the Kubernetes Job on the chosen cluster.
func (w *World) Run(p authz.Person, s Spec) (Job, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if err := w.require(p, authz.RunJobs, "job"); err != nil {
		return Job{}, err
	}
	pl, err := w.plan(p, s)
	if err != nil {
		return Job{}, err
	}
	for _, v := range pl.Verdicts {
		if v.Cluster != pl.Pick || !v.Fits {
			continue
		}
		c, err := w.cluster(p, v.Cluster)
		if err != nil {
			return Job{}, err
		}
		j := Job{Name: fmt.Sprintf("job-%d", len(w.jobs)+1), org: p.Org, Cluster: c.ID, GPUs: len(v.Nodes) * GPUsPerNode, Hours: s.Hours}
		if err := w.client(c).CreateJob(j.Name, c.GPU, GPUsPerNode, len(v.Nodes)); err != nil {
			return Job{}, err
		}
		for _, name := range v.Nodes {
			i := c.nodes[name]
			i.Job, i.Team, i.Util[0] = j.Name, "your request", 91
		}
		w.jobs = append(w.jobs, j)
		w.record(p, "run job", j.Name, "started on "+c.ID)
		return j, nil
	}
	return Job{}, fmt.Errorf("%w: no cluster has room; %s", ErrConflict, pl.RecallText)
}

// Recover takes back the offers a plan asked for.
func (w *World) Recover(p authz.Person, s Spec) ([]Offer, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if err := w.require(p, authz.SellIdle, "recall"); err != nil {
		return nil, err
	}
	pl, err := w.plan(p, s)
	if err != nil {
		return nil, err
	}
	out := []Offer{}
	for _, id := range pl.Recall {
		o, err := w.recall(p, id)
		if err != nil {
			return out, err
		}
		out = append(out, o)
	}
	if len(out) == 0 {
		return out, fmt.Errorf("%w: nothing needs to be recalled", ErrConflict)
	}
	return out, nil
}
